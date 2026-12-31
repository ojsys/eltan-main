import datetime
import shutil
import tempfile
from decimal import Decimal
from io import BytesIO

from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from account.models import CustomUser
from core.models import SiteSettings
from core.models_cms import FAQ, Feature, HomePage, Partner
from events.models import EventQuestion, EventRegistration, EventSetup, EventSpeaker, EventType
from gallery.models import Album, Photo
from membership.models import Events, ExcoMember, News, Sigs

from .content import CONTENT, SINGLES


def picture(name='pic.png'):
    data = BytesIO()
    Image.new('RGB', (40, 30), 'orange').save(data, 'PNG')
    return SimpleUploadedFile(name, data.getvalue(), 'image/png')


def as_post(schema, **changes):
    """What the browser sends back for a form it was given, with some fields changed."""
    data = {}
    for f in schema['fields']:
        if f['kind'] in ('file', 'files'):
            continue
        if f['kind'] == 'checkbox':
            if f['value']:
                data[f['name']] = 'on'
        else:
            data[f['name']] = f['value']
    data.update(changes)
    return {k: v for k, v in data.items() if v is not None}


def formset_post(schema, rows=None):
    prefix = schema['prefix']
    data = {f'{prefix}-INITIAL_FORMS': schema['initial'], f'{prefix}-MIN_NUM_FORMS': 0, f'{prefix}-MAX_NUM_FORMS': 1000}
    if rows is None:
        for row in schema['rows']:
            data.update(as_post(row))
        data[f'{prefix}-TOTAL_FORMS'] = len(schema['rows'])
    else:
        for i, row in enumerate(rows):
            data.update({f'{prefix}-{i}-{k}': v for k, v in row.items()})
        data[f'{prefix}-TOTAL_FORMS'] = len(rows)
    return data


class DeskTestCase(TestCase):
    def setUp(self):
        media = tempfile.mkdtemp(prefix='eltan-staff-tests-')
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)
        self.admin = CustomUser.objects.create_superuser(
            email='admin@example.com', password='pw12345!', first_name='Ada', last_name='Eze', gender='F')
        self.client.force_login(self.admin)
        self.webinar = EventType.objects.get(slug='webinar')
        self.workshop = EventType.objects.get(slug='workshop')
        self.day = timezone.localdate() + datetime.timedelta(days=10)

    def staff(self, *permissions, email='staff@example.com'):
        user = CustomUser.objects.create_user(
            email=email, password='pw12345!', first_name='Sam', last_name='Obi', is_staff=True)
        for name in permissions:
            app, codename = name.split('.')
            user.user_permissions.add(Permission.objects.get(content_type__app_label=app, codename=codename))
        return user

    def props(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, url)
        return response.inertia['props']

    def post_event(self, url, button='publish', speakers=None, questions=None, files=None, **changes):
        props = self.props(url)
        data = {**as_post(props['form'], **changes), **formset_post(props['speakers'], speakers),
                **formset_post(props['questions'], questions), button: '1', **(files or {})}
        return self.client.post(url, data)

    def new_webinar(self, **changes):
        values = {'event_type': self.webinar.pk, 'event_title': 'Teaching Phonics', 'event_desc': '<p>All about it.</p>',
                  'event_date': self.day.isoformat(), 'start_time': '16:00', 'end_time': '17:30', **changes}
        response = self.post_event(f"{reverse('staff:event_new')}?category=webinar", **values)
        return response, Events.objects.order_by('-pk').first()


class AccessTests(DeskTestCase):
    def test_only_staff_come_in(self):
        self.client.logout()
        self.assertIn(reverse('login'), self.client.get(reverse('staff:home'))['Location'])
        member = CustomUser.objects.create_user(email='m@example.com', password='pw12345!', first_name='M', last_name='N')
        self.client.force_login(member)
        for url in ('/staff/', '/staff/events/', '/staff/events/new/', '/staff/content/news/', '/staff/settings/home/'):
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_staff_without_permissions_see_an_empty_desk(self):
        self.client.force_login(self.staff())
        props = self.props(reverse('staff:home'))
        self.assertIsNone(props['events'])
        self.assertEqual(props['categories'], [])
        self.assertNotIn('Site content', [g['title'] for g in props['desk']['groups']])
        for url in ('/staff/events/', '/staff/events/new/', '/staff/content/news/', '/staff/settings/site/'):
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_each_permission_opens_only_its_own_section(self):
        self.client.force_login(self.staff('membership.view_news', 'membership.change_news'))
        self.assertEqual(self.client.get('/staff/content/news/').status_code, 200)
        self.assertEqual(self.props('/staff/content/news/')['newUrl'], '')
        self.assertEqual(self.client.get('/staff/content/news/new/').status_code, 403)
        self.assertEqual(self.client.get('/staff/content/faqs/').status_code, 403)
        story = News.objects.create(headline='A', author='B', content='<p>C</p>')
        self.assertEqual(self.client.post(f'/staff/content/news/{story.pk}/delete/').status_code, 403)

    def test_viewing_events_does_not_allow_changing_them(self):
        _, event = self.new_webinar()
        self.client.force_login(self.staff('membership.view_events'))
        self.assertEqual(self.client.get('/staff/events/').status_code, 200)
        for path in ('', 'unpublish/', 'delete/'):
            self.assertEqual(self.client.post(f'/staff/events/{event.pk}/{path}').status_code, 403)

    def test_the_desk_is_closed_while_viewing_as_someone_else(self):
        target = self.staff('membership.view_events')
        self.client.post(reverse('impersonate_user', args=[target.pk]))
        self.assertRedirects(self.client.get('/staff/events/'), reverse('dash'), fetch_redirect_response=False)

    def test_changes_need_a_post(self):
        _, event = self.new_webinar()
        self.assertEqual(self.client.get(reverse('staff:event_unpublish', args=[event.pk])).status_code, 405)

    def test_conference_verification_still_opens(self):
        self.assertEqual(self.client.get(reverse('conference_verification')).status_code, 200)


class EventFormTests(DeskTestCase):
    def test_a_webinar_in_one_go(self):
        response, event = self.new_webinar(member_fee='0', guest_fee='1500')
        self.assertRedirects(response, reverse('staff:event_edit', args=[event.pk]))
        setup = event.setup
        self.assertTrue(event.is_published and setup.accepts_registrations and setup.issues_certificates)
        self.assertEqual((event.event_location, setup.mode), ('Online', 'online'))
        self.assertEqual(timezone.localtime(setup.starts_at).isoformat()[:16], f'{self.day}T16:00')
        self.assertEqual(setup.guest_fee, Decimal('1500'))
        self.assertEqual(len(setup.attendance_code), 6)
        self.assertEqual(event.questions.count(), 3)
        self.assertTrue(LogEntry.objects.filter(object_id=event.pk, user=self.admin).exists())
        self.client.logout()
        self.assertContains(self.client.get(reverse('events:detail', args=[event.pk])), 'Teaching Phonics')

    def test_the_category_sets_the_starting_values(self):
        fields = {f['name']: f['value'] for f in self.props('/staff/events/new/?category=workshop')['form']['fields']}
        kinds = {f['name']: f['kind'] for f in self.props('/staff/events/new/')['form']['fields']}
        self.assertEqual(kinds['event_desc'], 'richtext')
        self.assertEqual(fields['event_type'], str(self.workshop.pk))
        self.assertEqual(fields['mode'], self.workshop.default_mode)
        self.assertEqual(fields['certificate_title'], self.workshop.default_certificate_title)

    def test_a_draft_needs_little_and_stays_private(self):
        response = self.post_event('/staff/events/new/?category=webinar', button='draft',
                                   event_title='Idea', event_date=self.day.isoformat())
        event = Events.objects.get()
        self.assertRedirects(response, reverse('staff:event_edit', args=[event.pk]))
        self.assertFalse(event.is_published)
        page = reverse('events:detail', args=[event.pk])
        self.assertEqual(self.client.get(page).status_code, 200)            # staff preview
        self.client.force_login(self.staff(email='other@example.com'))
        self.assertEqual(self.client.get(page).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(page).status_code, 404)

    def test_publishing_says_what_is_missing(self):
        response, event = self.new_webinar(event_desc='', start_time='', end_time='')
        self.assertIsNone(event)
        errors = {f['name'] for f in response.inertia['props']['form']['fields'] if f['error']}
        self.assertEqual(errors, {'event_desc', 'start_time', 'end_time'})

    def test_publishing_a_draft(self):
        self.post_event('/staff/events/new/?category=workshop', button='draft', event_title='Idea', event_date=self.day.isoformat())
        event = Events.objects.get()
        url = reverse('staff:event_edit', args=[event.pk])
        self.post_event(url, event_desc='<p>x</p>', start_time='09:00', event_location='Online', mode='in_person')
        event.refresh_from_db()
        self.assertFalse(event.is_published)                                 # "Online" is no venue
        self.post_event(url, event_desc='<p>x</p>', start_time='09:00', event_location='Abuja', mode='in_person')
        event.refresh_from_db()
        self.assertTrue(event.is_published)

    def test_times_must_make_sense(self):
        response, event = self.new_webinar(start_time='16:00', end_time='15:00')
        self.assertIsNone(event)
        response, event = self.new_webinar(start_time='22:00', end_time='01:00',
                                           event_end_date=(self.day + datetime.timedelta(days=1)).isoformat())
        self.assertEqual(event.setup.ends_at - event.setup.starts_at, datetime.timedelta(hours=3))

    def test_saving_an_untouched_event_changes_nothing(self):
        _, event = self.new_webinar(capacity='40', registration_closes_at=f'{self.day}T12:00', cpd_hours='1.5')
        before = EventSetup.objects.filter(event=event).values().get()
        response = self.post_event(reverse('staff:event_edit', args=[event.pk]), button='save')
        self.assertEqual(response.status_code, 302)
        after = EventSetup.objects.filter(event=event).values().get()
        before.pop('updated_at'), after.pop('updated_at')
        self.assertEqual(before, after)
        self.assertEqual(event.questions.count(), 3)

    def test_settings_only_the_admin_shows_survive_an_edit(self):
        _, event = self.new_webinar()
        EventSetup.objects.filter(event=event).update(badge_label='Phonics', certificate_name_x=0.4)
        self.post_event(reverse('staff:event_edit', args=[event.pk]), button='save', event_title='New title')
        setup = EventSetup.objects.get(event=event)
        self.assertEqual((setup.badge_label, setup.certificate_name_x, setup.event.event_title), ('Phonics', 0.4, 'New title'))

    def test_speakers_questions_and_picture(self):
        response = self.post_event(
            '/staff/events/new/?category=webinar', event_title='T', event_desc='<p>x</p>', event_date=self.day.isoformat(),
            start_time='10:00', end_time='11:00', files={'event_image': picture(), 'speakers-0-photo': picture('a.png')},
            speakers=[{'name': 'Dr Bello', 'role': 'Lecturer', 'bio': ''}, {'name': '', 'role': '', 'bio': ''}],
            questions=[{'prompt': 'Best part?', 'kind': 'choice', 'choices': 'One\nTwo', 'required': 'on'}])
        event = Events.objects.get()
        self.assertEqual(response.status_code, 302)
        self.assertEqual([s.name for s in event.speakers.all()], ['Dr Bello'])
        self.assertEqual([q.prompt for q in event.questions.all()], ['Best part?'])
        self.assertTrue(event.event_image and event.speakers.get().photo)
        url = reverse('staff:event_edit', args=[event.pk])
        speaker = event.speakers.get()
        self.post_event(url, button='save', files={'event_image-clear': 'on', 'speakers-0-DELETE': 'on'},
                        speakers=[{'id': speaker.pk, 'name': 'Dr Bello', 'role': '', 'bio': ''}])
        event.refresh_from_db()
        self.assertFalse(event.event_image)
        self.assertEqual(event.speakers.count(), 0)

    def test_a_multiple_choice_question_needs_options(self):
        response = self.post_event(
            '/staff/events/new/?category=webinar', button='draft', event_title='T', event_date=self.day.isoformat(),
            questions=[{'prompt': 'Best part?', 'kind': 'choice', 'choices': 'One', 'required': 'on'}])
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Events.objects.exists())

    def test_registration_elsewhere_promises_no_certificate(self):
        _, event = self.new_webinar(registration='external', registration_link='https://example.org/form')
        self.assertEqual(event.registration_link, 'https://example.org/form')
        self.assertFalse(event.setup.accepts_registrations or event.setup.issues_certificates)

    def test_duplicating_an_event(self):
        _, first = self.new_webinar(joining_instructions='Bring a pen')
        first.event_image = picture()
        first.save()
        EventSpeaker.objects.create(event=first, name='Dr Bello', photo=picture('b.png'))
        EventSetup.objects.filter(event=first).update(badge_label='Phonics')
        first.questions.all().delete()
        EventQuestion.objects.create(event=first, prompt='Only one?', kind='text')
        later = self.day + datetime.timedelta(days=30)
        self.post_event(f"{reverse('staff:event_new')}?copy={first.pk}", event_date=later.isoformat())
        copy = Events.objects.exclude(pk=first.pk).get()
        self.assertEqual((copy.event_title, copy.event_date, copy.event_image.name), (first.event_title, later, first.event_image.name))
        self.assertEqual([q.prompt for q in copy.questions.all()], ['Only one?'])
        self.assertTrue(copy.speakers.get().photo)
        self.assertEqual((copy.setup.badge_label, copy.setup.joining_instructions), ('Phonics', 'Bring a pen'))
        self.assertNotEqual(copy.setup.attendance_code, first.setup.attendance_code)
        self.assertEqual(EventSpeaker.objects.filter(event=first).count(), 1)

    def test_an_event_from_before_categories_can_be_edited(self):
        event = Events.objects.create(event_title='Old', event_date=self.day, event_location='Lagos', event_desc='<p>x</p>')
        url = reverse('staff:event_edit', args=[event.pk])
        self.assertEqual(self.post_event(url, button='save').status_code, 200)          # it needs a category
        self.assertEqual(self.post_event(url, button='save', event_type=self.workshop.pk).status_code, 302)
        setup = EventSetup.objects.get(event=event)
        self.assertFalse(setup.accepts_registrations)

    def test_only_unused_drafts_can_be_deleted(self):
        _, event = self.new_webinar()
        url = reverse('staff:event_delete', args=[event.pk])
        self.client.post(url)
        self.assertTrue(Events.objects.filter(pk=event.pk).exists())
        registration = EventRegistration.objects.create(event=event, first_name='A', last_name='B', email='a@example.com')
        self.client.post(reverse('staff:event_unpublish', args=[event.pk]))
        self.client.post(url)
        self.assertTrue(Events.objects.filter(pk=event.pk).exists())
        registration.delete()
        self.client.post(url)
        self.assertFalse(Events.objects.filter(pk=event.pk).exists())

    def test_the_list_sorts_events_into_tabs(self):
        _, event = self.new_webinar()
        Events.objects.create(event_title='Gone', event_date=self.day - datetime.timedelta(days=60), event_location='Lagos', event_desc='x')
        Events.objects.create(event_title='Idea', event_date=self.day, event_location='Lagos', event_desc='x', is_published=False)
        for tab, title in (('upcoming', 'Teaching Phonics'), ('past', 'Gone'), ('drafts', 'Idea')):
            self.assertEqual([r['title'] for r in self.props(f'/staff/events/?tab={tab}')['rows']], [title])
        self.assertEqual([r['title'] for r in self.props('/staff/events/?q=gon')['rows']], ['Gone'])

    def test_the_overview_points_out_what_is_waiting(self):
        self.new_webinar()
        texts = ' '.join(i['text'] for i in self.props('/staff/')['attention'])
        self.assertIn('Teaching Phonics has no joining link yet', texts)


class ContentTests(DeskTestCase):
    def test_every_section_opens(self):
        for content in CONTENT:
            with self.subTest(content.slug):
                self.props(f'/staff/content/{content.slug}/')
                self.props(f'/staff/content/{content.slug}/new/')
        for single in SINGLES:
            with self.subTest(single.slug):
                self.props(f'/staff/settings/{single.slug}/')
        self.assertEqual(self.client.get('/staff/content/users/').status_code, 404)

    def add(self, slug, files=None, **values):
        url = f'/staff/content/{slug}/new/'
        schema = self.props(url)['sections'][0]['form']
        return self.client.post(url, {**as_post(schema, **values), **(files or {})})

    def test_news_from_writing_to_the_site(self):
        response = self.add('news', headline='Big news', author='Ada', content='<p>Read <strong>this</strong>.</p>')
        self.assertRedirects(response, '/staff/content/news/')
        story = News.objects.get()
        self.assertTrue(story.slug and story.is_published)
        self.client.post(f'/staff/content/news/{story.pk}/show/', {'live': '0'})
        self.assertEqual(self.client.get(reverse('news_detail', args=[story.pk])).status_code, 404)
        self.client.post(f'/staff/content/news/{story.pk}/delete/')
        self.assertFalse(News.objects.exists())

    def test_ordering(self):
        FAQ.objects.all().delete()
        for question in ('One', 'Two'):
            self.add('faqs', question=question, answer='<p>x</p>')
        second = FAQ.objects.get(question='Two')
        self.client.post(f'/staff/content/faqs/{second.pk}/move/', {'direction': 'up'})
        self.assertEqual([r['title'] for r in self.props('/staff/content/faqs/')['rows']], ['Two', 'One'])

    def test_a_required_picture_is_asked_for_once(self):
        self.assertEqual(self.add('partners', name='British Council').status_code, 200)
        self.assertEqual(self.add('partners', name='British Council', files={'logo': picture()}).status_code, 302)
        partner = Partner.objects.get()
        url = f'/staff/content/partners/{partner.pk}/'
        schema = self.props(url)['sections'][0]['form']
        self.assertEqual(self.client.post(url, as_post(schema, name='BC')).status_code, 302)
        partner.refresh_from_db()
        self.assertTrue(partner.name == 'BC' and partner.logo)

    def test_an_unlisted_icon_is_kept(self):
        feature = Feature.objects.create(icon='rocket', title='T', description='D')
        url = f'/staff/content/features/{feature.pk}/'
        self.client.post(url, as_post(self.props(url)['sections'][0]['form'], title='U'))
        feature.refresh_from_db()
        self.assertEqual((feature.icon, feature.title), ('rocket', 'U'))

    def test_a_leader_with_bad_dates_is_refused(self):
        response = self.add('leaders', full_name='A B', position='president', start_date='2024-01-01', end_date='2020-01-01')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ExcoMember.objects.exists())

    def test_a_group_is_hidden_rather_than_deleted(self):
        group = Sigs.objects.create(title='Literature', description='x')
        self.assertEqual(self.client.post(f'/staff/content/sigs/{group.pk}/delete/').status_code, 404)

    def test_home_page_text_and_site_details(self):
        HomePage.objects.all().delete()
        for slug, model, name, value in (('home', HomePage, 'hero_title', 'Teach better'), ('site', SiteSettings, 'contact_phone', '0800')):
            url = f'/staff/settings/{slug}/'
            for _ in range(2):          # the first save makes the row, the next one changes it
                data = {}
                for section in self.props(url)['sections']:
                    data.update(as_post(section['form']))
                self.assertEqual(self.client.post(url, {**data, name: value}).status_code, 302, slug)
            self.assertEqual(getattr(model.objects.get(), name), value)


class AlbumTests(DeskTestCase):
    """Albums are made, filled, shown and removed without the admin."""

    def make(self, **changes):
        form = self.props(reverse('staff:album_new'))['form']
        return self.client.post(reverse('staff:album_new'), as_post(form, **changes))

    def add(self, album):
        response = self.client.post(reverse('gallery:upload', args=[album.slug]), {'images': [picture()]},
                                    HTTP_ACCEPT='application/json')
        return response.json()['added'][0]

    def save(self, album, **changes):
        url = reverse('staff:album_edit', args=[album.pk])
        return self.client.post(url, as_post(self.props(url)['form'], **changes))

    def test_from_nothing_to_an_album_on_the_site(self):
        self.client.force_login(self.staff('gallery.add_album', 'gallery.change_album'))
        response = self.make(title='Lagos workshop', date='2026-11-20')
        album = Album.objects.get()
        self.assertRedirects(response, reverse('staff:album_edit', args=[album.pk]))
        self.assertEqual((album.slug, album.is_published, album.created_by.email), ('lagos-workshop', False, 'staff@example.com'))
        first, second = self.add(album), self.add(album)
        self.assertIn('/thumbs/', first['thumb'])
        self.save(album, publish='1', order=[second['id'], first['id']], cover=first['id'], title='Lagos workshop 2026',
                  layout='grid', **{f"caption-{first['id']}": 'Group photo'})
        album.refresh_from_db()
        self.assertTrue(album.is_published)
        self.assertEqual((album.title, album.layout, album.cover_id), ('Lagos workshop 2026', 'grid', first['id']))
        self.assertEqual([p.pk for p in album.photos.all()], [second['id'], first['id']])
        self.assertEqual(Photo.objects.get(pk=first['id']).caption, 'Group photo')
        self.client.logout()
        self.assertContains(self.client.get(album.get_absolute_url()), 'Group photo')
        self.assertEqual(LogEntry.objects.filter(content_type__model='album').count(), 2)

    def test_an_album_from_an_event_takes_its_category(self):
        event = Events.objects.create(event_title='Phonics', event_date=self.day, event_location='Jos', event_desc='x')
        EventSetup.objects.create(event=event, event_type=self.workshop)
        self.make(title='Phonics', event=event.pk)
        self.assertEqual(Album.objects.get().category, self.workshop)

    def test_an_empty_album_is_not_put_on_the_site(self):
        album = Album.objects.create(title='Empty')
        response = self.save(album, publish='1', title='Renamed')
        self.assertIn('Add at least one photo', response.inertia['props']['form']['error'])
        self.client.post(reverse('staff:album_show', args=[album.pk]), {'live': '1'})
        only = self.add(album)
        self.save(album, publish='1', delete=only['id'])           # the last photo goes in the same save
        album.refresh_from_db()
        self.assertEqual((album.is_published, album.title), (False, 'Empty'))
        self.assertEqual(album.photos.count(), 1)

    def test_a_failed_save_changes_nothing(self):
        album = Album.objects.create(title='Kept')
        photo = self.add(album)
        response = self.save(album, title='', delete=photo['id'])
        self.assertEqual(response.inertia['props']['album']['title'], 'Kept')
        self.assertTrue(album.photos.exists())

    def test_the_list_shows_hides_and_searches(self):
        album = Album.objects.create(title='Abuja 2026')
        Album.objects.create(title='Kano 2025')
        self.add(album)
        rows = self.props(reverse('staff:albums') + '?q=abuja')['rows']
        self.assertEqual([r['title'] for r in rows], ['Abuja 2026'])
        self.assertIn('1 photo', rows[0]['subtitle'])
        for live in ('1', '0'):
            self.client.post(rows[0]['showUrl'], {'live': live})
            album.refresh_from_db()
            self.assertEqual(album.is_published, live == '1')

    def test_deleting_an_album(self):
        album = Album.objects.create(title='Mistake')
        self.assertRedirects(self.client.post(reverse('staff:album_delete', args=[album.pk])), reverse('staff:albums'))
        self.assertFalse(Album.objects.exists())

    def test_each_step_needs_its_permission(self):
        album = Album.objects.create(title='A')
        self.client.force_login(self.staff())
        for name, args in [('albums', []), ('album_new', []), ('album_edit', [album.pk])]:
            self.assertEqual(self.client.get(reverse(f'staff:{name}', args=args)).status_code, 403, name)
        self.client.force_login(self.staff('gallery.change_album', email='two@example.com'))
        self.assertEqual(self.client.get(reverse('staff:album_new')).status_code, 403)
        self.assertEqual(self.client.post(reverse('staff:album_delete', args=[album.pk])).status_code, 403)
        self.assertEqual(self.props(reverse('staff:album_edit', args=[album.pk]))['album']['deleteUrl'], '')

    def test_nothing_on_the_desk_sends_gallery_work_to_the_admin(self):
        links = [i['url'] for g in self.props(reverse('staff:home'))['desk']['groups'] for i in g['items']]
        self.assertIn('/staff/gallery/', links)
        self.assertFalse([u for u in links if 'admin/gallery' in u])
