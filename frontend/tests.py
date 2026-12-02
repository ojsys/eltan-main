import json
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from membership.models import Events, News

INERTIA = {'HTTP_X_INERTIA': 'true'}


class AdapterTests(TestCase):
    """The Inertia protocol: first visit is HTML, later visits are JSON."""

    def test_first_visit_is_a_full_page_with_the_data_in_it(self):
        response = self.client.get(reverse('about'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'frontend/app.html')
        self.assertContains(response, 'id="app" data-page=')
        self.assertContains(response, '<title inertia>About | ')
        self.assertIn('X-Inertia', response['Vary'])
        self.assertEqual(response.inertia['component'], 'Public/About')

    def test_inertia_visit_gets_json(self):
        with mock.patch('frontend.inertia.asset_version', return_value='v1'):
            response = self.client.get(reverse('about'), HTTP_X_INERTIA_VERSION='v1', **INERTIA)
        self.assertEqual(response['X-Inertia'], 'true')
        page = json.loads(response.content)
        self.assertEqual(page['component'], 'Public/About')
        self.assertEqual(page['url'], '/about/')
        self.assertIn('auth', page['props'])
        self.assertEqual(page['props']['errors'], {})

    def test_stale_javascript_reloads_the_page(self):
        with mock.patch('frontend.inertia.asset_version', return_value='new'):
            response = self.client.get(reverse('about'), HTTP_X_INERTIA_VERSION='old', **INERTIA)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response['X-Inertia-Location'], '/about/')

    def test_partial_reload_sends_only_what_was_asked(self):
        with mock.patch('frontend.inertia.asset_version', return_value=''):
            response = self.client.get(reverse('about'), HTTP_X_INERTIA_PARTIAL_DATA='past',
                                       HTTP_X_INERTIA_PARTIAL_COMPONENT='Public/About', **INERTIA)
        self.assertEqual(set(json.loads(response.content)['props']), {'past', 'errors', 'flash'})

    def test_shared_props_name_the_signed_in_member(self):
        user = get_user_model().objects.create_user(email='ada@example.com', password='x-pass-123',
                                                    first_name='Ada', last_name='Obi', gender='Female')
        self.client.force_login(user)
        auth = self.client.get(reverse('about')).inertia['props']['auth']['user']
        self.assertEqual(auth['initials'], 'AO')
        self.assertEqual(auth['email'], 'ada@example.com')
        self.assertNotIn('password', json.dumps(auth))

    def test_guests_have_no_user(self):
        self.assertIsNone(self.client.get(reverse('about')).inertia['props']['auth']['user'])


class PublicPageTests(TestCase):
    def test_home_page_props(self):
        Events.objects.create(event_title='Phonics Webinar', event_date=timezone.now().date() + timedelta(days=7),
                              event_location='Online', event_desc='<p>x</p>')
        News.objects.create(headline='Conference recap', author='ELTAN', content='<p>Hi</p>')
        page = self.client.get(reverse('home')).inertia
        self.assertEqual(page['component'], 'Public/Home')
        self.assertEqual([e['title'] for e in page['props']['events']], ['Phonics Webinar'])
        self.assertEqual([n['headline'] for n in page['props']['news']], ['Conference recap'])
        self.assertEqual(len(page['props']['stats']), 4)

    def test_unpublished_news_is_hidden(self):
        hidden = News.objects.create(headline='Draft', author='ELTAN', is_published=False)
        shown = News.objects.create(headline='Out now', author='ELTAN')
        stories = self.client.get(reverse('news')).inertia['props']['stories']
        self.assertEqual([s['headline'] for s in stories], ['Out now'])
        self.assertEqual(self.client.get(reverse('news_detail', args=[hidden.pk])).status_code, 404)
        story = self.client.get(reverse('news_detail', args=[shown.pk])).inertia['props']['story']
        self.assertEqual(story['headline'], 'Out now')

    def test_missing_story_is_404_not_500(self):
        self.assertEqual(self.client.get(reverse('news_detail', args=[999])).status_code, 404)


class AuthPageTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email='ada@example.com', password='right-pass-123', first_name='Ada', last_name='Obi', gender='Female')

    def test_wrong_password_comes_back_as_an_error_prop(self):
        response = self.client.post(reverse('login'), {'username': 'ada@example.com', 'password': 'nope'}, **INERTIA)
        page = json.loads(response.content)
        self.assertEqual(page['component'], 'Auth/Login')
        self.assertIn('__all__', page['props']['errors'])
        self.assertEqual(page['props']['email'], 'ada@example.com')

    def test_signing_in_leaves_the_react_app_for_the_member_area(self):
        response = self.client.post(reverse('login'), {'username': 'ada@example.com', 'password': 'right-pass-123'}, **INERTIA)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response['X-Inertia-Location'], reverse('subscribe'))

    def test_sign_in_without_javascript_router_is_an_ordinary_redirect(self):
        response = self.client.post(reverse('login'), {'username': 'ada@example.com', 'password': 'right-pass-123'})
        self.assertRedirects(response, reverse('subscribe'), fetch_redirect_response=False)

    def test_next_is_followed_only_on_this_site(self):
        response = self.client.post(reverse('login') + '?next=/jeltan/',
                                    {'username': 'ada@example.com', 'password': 'right-pass-123'})
        self.assertRedirects(response, '/jeltan/', fetch_redirect_response=False)
        self.client.logout()
        response = self.client.post(reverse('login') + '?next=https://evil.example/',
                                    {'username': 'ada@example.com', 'password': 'right-pass-123'})
        self.assertRedirects(response, reverse('subscribe'), fetch_redirect_response=False)

    def test_register_errors_and_choices(self):
        page = self.client.get(reverse('register')).inertia
        self.assertTrue(page['props']['states'])
        self.assertTrue(page['props']['genders'])
        response = self.client.post(reverse('register'), {'email': 'ada@example.com', 'password1': 'a', 'password2': 'b'}, **INERTIA)
        errors = json.loads(response.content)['props']['errors']
        self.assertIn('email', errors)
        self.assertIn('first_name', errors)

    def test_password_reset_pages(self):
        page = self.client.get(reverse('password_reset')).inertia
        self.assertEqual((page['component'], page['props']['step']), ('Auth/PasswordReset', 'request'))
        response = self.client.post(reverse('password_reset'), {'email': 'ada@example.com'})
        self.assertRedirects(response, reverse('password_reset_done'))
        self.assertEqual(self.client.get(reverse('password_reset_done')).inertia['props']['step'], 'sent')
        bad = self.client.get(reverse('password_reset_confirm', args=['MQ', 'bad-token']))
        self.assertEqual(bad.inertia['props']['step'], 'invalid')
