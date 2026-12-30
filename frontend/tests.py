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
        Events.objects.create(event_title='Phonics Webinar', event_date=timezone.localdate() + timedelta(days=7),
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


class MemberPageTests(TestCase):
    def setUp(self):
        from membership.models import MemberProfile, Subscription

        self.user = get_user_model().objects.create_user(
            email='ada@example.com', password='right-pass-123', first_name='Ada', last_name='Obi', gender='Female')
        MemberProfile.objects.get_or_create(user=self.user)
        self.client.force_login(self.user)
        today = timezone.localdate()
        self.current = Subscription.objects.create(
            user=self.user, eltan_year='2026-2027', payment_status='paid', certificate_status='approved')
        Subscription.objects.filter(pk=self.current.pk).update(
            start_date=today - timedelta(days=10), end_date=today + timedelta(days=300))
        self.old = Subscription.objects.create(
            user=self.user, eltan_year='2024-2025', payment_status='paid', certificate_status='approved')
        Subscription.objects.filter(pk=self.old.pk).update(
            start_date=today - timedelta(days=800), end_date=today - timedelta(days=435))

    def test_dashboard_shows_the_active_membership(self):
        props = self.client.get(reverse('dash')).inertia['props']
        self.assertEqual(props['membership']['year'], '2026-2027')
        self.assertTrue(props['membership']['canDownloadCertificate'])

    def test_certificates_page_states(self):
        props = self.client.get(reverse('list_certificates')).inertia['props']
        self.assertEqual(props['current']['state'], 'download')
        self.assertEqual(props['current']['url'], reverse('generate_certificate', args=[self.current.pk]))
        # An ended year is not offered as "complete payment".
        self.assertEqual([p['state'] for p in props['past']], ['unavailable'])

    def test_conferences_page_lists_nothing_for_a_new_member(self):
        props = self.client.get(reverse('my_conferences')).inertia['props']
        self.assertEqual(props['registrations'], [])

    def test_profile_update_saves_and_returns_to_the_dashboard(self):
        page = self.client.get(reverse('profile_update')).inertia
        self.assertEqual(page['component'], 'Member/ProfileUpdate')
        state = page['props']['states'][0]['value']
        self.assertNotIn('select', [g['value'].lower() for g in page['props']['genders']])
        response = self.client.post(reverse('profile_update'), {
            'gender': 'female', 'phone_number': '08030000000', 'city': 'Jos', 'state': state, 'country': 'Nigeria',
        })
        self.assertRedirects(response, reverse('dash'), fetch_redirect_response=False)
        self.user.memberprofile.refresh_from_db()
        self.assertEqual(self.user.memberprofile.city, 'Jos')

    def test_profile_update_errors_come_back_as_props(self):
        response = self.client.post(reverse('profile_update'), {'gender': 'Nonsense'}, **INERTIA)
        self.assertIn('gender', json.loads(response.content)['props']['errors'])


@mock.patch('membership.views.send_subscription_receipt', return_value=(True, None))
class SubscribeFlowTests(TestCase):
    """The subscribe page's forms are plain posts; the payment rules are unchanged."""

    def setUp(self):
        from membership.models import ELTANYearSetting

        ELTANYearSetting.objects.get_or_create(eltan_year='2026-2027')
        self.user = get_user_model().objects.create_user(
            email='ada@example.com', password='right-pass-123', first_name='Ada', last_name='Obi', gender='female')
        self.client.force_login(self.user)

    def upload(self, name):
        from django.core.files.uploadedfile import SimpleUploadedFile
        return SimpleUploadedFile(name, b'%PDF-1.4 test', content_type='application/pdf')

    def test_page_offers_types_with_fees_and_the_bank_account(self, _receipt):
        props = self.client.get(reverse('subscribe')).inertia['props']
        self.assertEqual({t['value']: t['fee'] for t in props['types']},
                         {'New Membership': 5500, 'Renew Membership': 3000})
        self.assertEqual(props['bank']['number'], '2002674132')
        self.assertEqual(props['urls']['paystack'], reverse('initiate_subscription_payment'))

    def test_bank_transfer_creates_a_pending_subscription(self, receipt):
        from membership.models import Subscription

        response = self.client.post(reverse('subscribe'), {
            'payment_method': 'manual', 'membership_type': 'New Membership', 'state_chapter': 'FCT',
            'eltan_year': '2026-2027', 'payment_proof': self.upload('proof.pdf'),
            'qualification_certificate': self.upload('degree.pdf'),
        })
        self.assertRedirects(response, reverse('subscription_pending'), fetch_redirect_response=False)
        sub = Subscription.objects.get(user=self.user)
        self.assertEqual((sub.payment_status, sub.payment_amount, sub.eltan_year), ('pending', 5500, '2026-2027'))
        receipt.assert_called_once()

    def test_completing_a_past_year_updates_that_subscription(self, receipt):
        from membership.models import Subscription

        pending = Subscription.objects.create(user=self.user, eltan_year='2026-2027', payment_status='pending',
                                              membership_type='Renew Membership')
        url = reverse('complete_subscription_payment', args=[pending.pk])
        props = self.client.get(url).inertia['props']
        self.assertEqual(props['completing']['year'], '2026-2027')
        self.assertEqual(props['urls']['manual'], url)

        response = self.client.post(url, {
            'payment_method': 'manual', 'membership_type': 'Renew Membership', 'state_chapter': 'FCT',
            'eltan_year': '2026-2027', 'payment_proof': self.upload('proof.pdf'),
        })
        self.assertRedirects(response, reverse('subscription_pending'), fetch_redirect_response=False)
        self.assertEqual(Subscription.objects.filter(user=self.user).count(), 1)
        pending.refresh_from_db()
        self.assertEqual(pending.payment_amount, 3000)
        self.assertTrue(pending.payment_proof)

    def test_someone_elses_subscription_is_refused(self, _receipt):
        from membership.models import Subscription

        other = get_user_model().objects.create_user(email='b@example.com', password='x-pass-123', first_name='B', last_name='C', gender='male')
        theirs = Subscription.objects.create(user=other, eltan_year='2026-2027', payment_status='pending')
        response = self.client.get(reverse('complete_subscription_payment', args=[theirs.pk]))
        self.assertRedirects(response, reverse('list_certificates'), fetch_redirect_response=False)

    @mock.patch('membership.views.requests.post')
    def test_paystack_hands_off_to_the_authorization_url(self, post, _receipt):
        post.return_value.json.return_value = {'data': {'authorization_url': 'https://checkout.paystack.com/abc'}}
        post.return_value.raise_for_status.return_value = None
        response = self.client.post(reverse('initiate_subscription_payment'), {
            'membership_type': 'New Membership', 'state_chapter': 'FCT', 'eltan_year': '2026-2027',
        })
        self.assertRedirects(response, 'https://checkout.paystack.com/abc', fetch_redirect_response=False)
        self.assertEqual(post.call_args.kwargs['json']['amount'], 550000)

    def test_outcome_pages(self, _receipt):
        self.assertEqual(self.client.get(reverse('subscribe_success')).inertia['props']['outcome'], 'paid')
        self.assertEqual(self.client.get(reverse('subscription_pending')).inertia['props']['outcome'], 'pending')


class FormSchemaTests(TestCase):
    """frontend.forms describes Django forms for the React <DjangoForm>."""

    def test_field_kinds_values_and_errors(self):
        from django import forms

        from .forms import form_schema

        class Sample(forms.Form):
            name = forms.CharField(help_text='Your name')
            age = forms.IntegerField(required=False)
            when = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
            kind = forms.ChoiceField(choices=[('a', 'A'), ('b', 'B')], widget=forms.RadioSelect)
            score = forms.IntegerField(widget=forms.RadioSelect(choices=[(1, '1'), (2, '2')]))
            agree = forms.BooleanField(required=False)
            notes = forms.CharField(widget=forms.Textarea(attrs={'rows': 3}), required=False)
            upload = forms.FileField(required=False)

        form = Sample(data={'name': '', 'kind': 'b', 'agree': 'on'})
        form.is_valid()
        fields = {f['name']: f for f in form_schema(form)['fields']}
        self.assertEqual(fields['name']['error'], 'This field is required.')
        self.assertEqual(fields['age']['kind'], 'number')
        self.assertEqual(fields['when']['kind'], 'date')
        self.assertEqual((fields['kind']['kind'], fields['kind']['value']), ('radio', 'b'))
        self.assertEqual([c['value'] for c in fields['score']['choices']], ['1', '2'])
        self.assertIs(fields['agree']['value'], True)
        self.assertEqual(fields['notes']['attrs'], {'rows': 3})
        self.assertEqual(fields['upload']['kind'], 'file')

    def test_formset_schema_has_management_data_and_a_blank_row(self):
        from journal.forms import SubmissionAuthorFormSet

        from .forms import formset_schema

        schema = formset_schema(SubmissionAuthorFormSet(prefix='authors'))
        self.assertEqual(schema['prefix'], 'authors')
        self.assertIn('authors-TOTAL_FORMS', schema['management'])
        self.assertTrue(schema['rows'])
        self.assertTrue(any('__prefix__' in f['name'] for f in schema['empty']['fields']))


class NigerianTimeTests(TestCase):
    """The site keeps Nigerian time: typed, shown and counted in days."""

    def test_a_time_typed_in_the_admin_is_nigerian(self):
        from datetime import timezone as dt_timezone
        from django import forms

        value = forms.DateTimeField().clean('2027-03-10 16:00')
        self.assertEqual(value.astimezone(dt_timezone.utc).hour, 15)

    def test_the_day_turns_at_nigerian_midnight(self):
        from datetime import date, datetime, timezone as dt_timezone
        from unittest.mock import patch
        from django.utils import timezone

        with patch.object(timezone, 'now', return_value=datetime(2027, 3, 9, 23, 30, tzinfo=dt_timezone.utc)):
            self.assertEqual(timezone.localdate(), date(2027, 3, 10))

    def test_a_date_chosen_for_an_article_is_the_date_cited(self):
        from datetime import datetime
        from types import SimpleNamespace
        from django.utils import timezone
        from journal import props

        # Midnight in Nigeria is still the day, month and year before in UTC.
        issue = SimpleNamespace(published_at=timezone.make_aware(datetime(2027, 1, 1)), year=2027)
        self.assertEqual(props.issue_date(issue), 'January 2027')

    def test_mysql_converts_by_offset_not_by_zone_name(self):
        from eltanweb.mysql.base import DatabaseWrapper
        from django.db import connection

        mysql = DatabaseWrapper({**connection.settings_dict, 'ENGINE': 'eltanweb.mysql', 'OPTIONS': {}})
        sql, params = mysql.ops.datetime_cast_date_sql('created_at', (), 'Africa/Lagos')
        self.assertEqual((sql, params), ('DATE(CONVERT_TZ(created_at, %s, %s))', ('+00:00', '+01:00')))
        self.assertEqual(mysql.ops.datetime_cast_date_sql('created_at', (), 'UTC')[0], 'DATE(created_at)')
