import io
import shutil
import tempfile
from datetime import timedelta

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from account.models import CustomUser
from events import services as event_services
from events.models import EventSetup
from membership.models import Events, MemberProfile, Subscription
from portfolio.models import PortfolioProfile

from . import services
from .models import (
    MEMBERS,
    PRIVATE,
    PUBLIC,
    Comment,
    Connection,
    DeletionRequest,
    NetworkSettings,
    Notification,
    Profile,
    Report,
    Update,
)


def image_upload(name='photo.jpg', size=(2400, 1800), fmt='JPEG'):
    buffer = io.BytesIO()
    Image.new('RGB', size, (200, 120, 40)).save(buffer, format=fmt)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=f'image/{fmt.lower()}')


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', SITE_URL='https://eltan.test')
class NetworkTestCase(TestCase):
    def setUp(self):
        media = tempfile.mkdtemp(prefix='eltan-profiles-tests-')
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)
        mail.outbox = []

    def make_user(self, email, first='Ngozi', last='Okafor', member=True):
        user = CustomUser.objects.create_user(email=email, password='pw-for-tests-only', first_name=first, last_name=last)
        if member:
            subscription = Subscription.objects.create(
                user=user, eltan_year='2026-2027', payment_status='paid', membership_type='New Membership',
                end_date=timezone.localdate() + timedelta(days=200),
            )
            Subscription.objects.filter(pk=subscription.pk).update(start_date=timezone.localdate() - timedelta(days=10))
        return user

    def published(self, user, **fields):
        profile = Profile.for_user(user)
        for name, value in fields.items():
            setattr(profile, name, value)
        profile.save()
        services.publish(profile)
        return profile


class ProfileCreationTests(NetworkTestCase):
    """PR-12: existing accounts get a profile that stays private until the member publishes it."""

    def test_a_new_profile_is_unpublished_and_prefilled(self):
        user = self.make_user('ngozi@example.com')
        MemberProfile.objects.update_or_create(user=user, defaults={'state': 'KD', 'phone_number': '08030000000'})
        PortfolioProfile.objects.create(user=user, headline='English teacher, Kaduna', bio='Twenty years in the classroom.')
        profile = Profile.for_user(user)
        self.assertFalse(profile.is_published)
        self.assertEqual(profile.username, 'ngozi-okafor')
        self.assertEqual((profile.state, profile.phone, profile.headline), ('KD', '08030000000', 'English teacher, Kaduna'))

    def test_usernames_are_unique(self):
        a = Profile.for_user(self.make_user('a@example.com'))
        b = Profile.for_user(self.make_user('b@example.com'))
        self.assertEqual((a.username, b.username), ('ngozi-okafor', 'ngozi-okafor-2'))

    def test_an_unpublished_profile_is_not_found_by_others(self):
        owner = self.make_user('owner@example.com')
        profile = Profile.for_user(owner)
        url = profile.get_absolute_url()
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.make_user('other@example.com', 'Ade'))
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(owner)
        props = self.client.get(url).inertia['props']
        self.assertTrue(props['isOwner'])
        self.assertFalse(props['profile']['published'])

    def test_publishing_needs_membership_by_default(self):
        guest = self.make_user('guest@example.com', member=False)
        profile = Profile.for_user(guest)
        with self.assertRaises(services.NetworkError):
            services.publish(profile)
        settings = NetworkSettings.load()
        settings.publishing_requires_membership = False
        settings.save()
        services.publish(profile)
        self.assertTrue(Profile.objects.get(pk=profile.pk).is_published)

    def test_the_headline_is_shared_with_the_portfolio(self):
        user = self.make_user('n@example.com')
        PortfolioProfile.objects.create(user=user)
        profile = Profile.for_user(user)
        profile.headline = 'Lecturer, ABU Zaria'
        profile.save()
        self.assertEqual(PortfolioProfile.objects.get(user=user).headline, 'Lecturer, ABU Zaria')


class VisibilityTests(NetworkTestCase):
    """PR-2: a visitor never sees fields marked Members only or Private."""

    def setUp(self):
        super().setUp()
        self.owner = self.make_user('owner@example.com')
        self.profile = self.published(
            self.owner, institution='Queen Amina College', institution_visibility=MEMBERS,
            bio='Secret bio text', bio_visibility=PRIVATE, phone='08031112222',
            state='KD', specializations='Phonics, Literature',
        )
        self.url = self.profile.get_absolute_url()

    def test_email_and_phone_are_private_by_default(self):
        self.assertEqual((self.profile.email_visibility, self.profile.phone_visibility), (PRIVATE, PRIVATE))

    def test_a_visitor_sees_only_public_fields(self):
        page = self.client.get(self.url)
        self.assertContains(page, 'Ngozi Okafor')
        self.assertContains(page, 'Kaduna')
        self.assertNotContains(page, 'Queen Amina College')
        self.assertNotContains(page, 'Secret bio text')
        self.assertNotContains(page, 'owner@example.com')
        self.assertNotContains(page, '08031112222')

    def test_a_member_sees_members_only_fields_but_not_private_ones(self):
        self.client.force_login(self.make_user('member@example.com', 'Ade'))
        page = self.client.get(self.url)
        self.assertContains(page, 'Queen Amina College')
        self.assertNotContains(page, 'Secret bio text')

    def test_a_signed_in_non_member_counts_as_a_visitor(self):
        self.client.force_login(self.make_user('free@example.com', 'Ade', member=False))
        self.assertNotContains(self.client.get(self.url), 'Queen Amina College')

    def test_the_owner_sees_everything(self):
        self.client.force_login(self.owner)
        page = self.client.get(self.url)
        self.assertContains(page, 'Secret bio text')
        self.assertContains(page, 'Queen Amina College')

    def test_searching_a_hidden_field_does_not_reveal_the_member(self):
        directory = reverse('profiles:directory')
        visitor = self.client.get(directory, {'q': 'Queen Amina'})
        self.assertEqual(visitor.inertia['props']['people'], [])
        self.client.force_login(self.make_user('member@example.com', 'Ade'))
        member = self.client.get(directory, {'q': 'Queen Amina'})
        self.assertEqual([p['username'] for p in member.inertia['props']['people']], [self.profile.username])

    def test_seo_metadata_on_a_published_profile(self):
        page = self.client.get(self.url)
        self.assertContains(page, '<meta property="og:title" content="Ngozi Okafor | ELTAN">', html=False)
        self.assertContains(page, 'rel="canonical"')


class DirectoryTests(NetworkTestCase):
    """PR-5."""

    def setUp(self):
        super().setUp()
        self.ngozi = self.published(self.make_user('n@example.com'), state='KD', teaching_levels='senior_secondary',
                                    specializations='Literature')
        self.ade = self.published(self.make_user('a@example.com', 'Ade', 'Bello'), state='LA',
                                  teaching_levels='tertiary', specializations='ESP, Phonetics')
        Profile.for_user(self.make_user('hidden@example.com', 'Unpublished', 'Member'))

    def results(self, **params):
        people = self.client.get(reverse('profiles:directory'), params).inertia['props']['people']
        return [Profile.objects.get(username=person['username']) for person in people]

    def test_only_published_profiles_are_listed(self):
        self.assertEqual(self.results(), [self.ade, self.ngozi])

    def test_filters(self):
        self.assertEqual(self.results(q='ade'), [self.ade])
        self.assertEqual(self.results(state='KD'), [self.ngozi])
        self.assertEqual(self.results(level='tertiary'), [self.ade])
        self.assertEqual(self.results(specialization='phonetics'), [self.ade])

    def test_suspended_profiles_drop_out(self):
        self.ade.suspend('test')
        self.assertEqual(self.results(), [self.ngozi])
        self.assertEqual(self.client.get(self.ade.get_absolute_url()).status_code, 404)


class CertificateSectionTests(NetworkTestCase):
    """PR-4 / EV-10: certificates appear on the profile without a manual step."""

    def test_an_issued_event_certificate_appears(self):
        user = self.make_user('n@example.com')
        profile = self.published(user)
        event = Events.objects.create(
            event_title='Phonics Masterclass', event_date=timezone.localdate() + timedelta(days=3),
            event_location='Online', event_desc='x',
        )
        EventSetup.objects.create(event=event, accepts_registrations=True)
        registration = event_services.register(event, user=user)[0]
        event_services.mark_attended(registration)
        certificate = event_services.issue_certificate(registration, email=False)

        page = self.client.get(profile.get_absolute_url())
        self.assertContains(page, 'Phonics Masterclass')
        self.assertContains(page, certificate.get_verify_url())
        self.assertContains(page, reverse('events:detail', args=[event.pk]))


class EditTests(NetworkTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.make_user('n@example.com')
        self.client.force_login(self.user)
        self.profile = Profile.for_user(self.user)

    def form_data(self, **overrides):
        data = {
            'username': 'ngozi', 'headline': 'Teacher', 'institution': 'GSS Kaduna', 'state': 'KD', 'bio': 'Hi',
            'teaching_levels': ['primary', 'tertiary'], 'specializations': 'Phonics, phonics , ESP', 'phone': '',
            'qualifications-TOTAL_FORMS': '1', 'qualifications-INITIAL_FORMS': '0',
            'qualifications-MIN_NUM_FORMS': '0', 'qualifications-MAX_NUM_FORMS': '20',
            'qualifications-0-title': 'B.A. (Ed) English', 'qualifications-0-organization': 'ABU Zaria',
            'qualifications-0-start_year': '2001', 'qualifications-0-end_year': '2005',
            'experiences-TOTAL_FORMS': '1', 'experiences-INITIAL_FORMS': '0',
            'experiences-MIN_NUM_FORMS': '0', 'experiences-MAX_NUM_FORMS': '30',
            'experiences-0-title': 'English teacher', 'experiences-0-organization': 'GSS Kaduna',
            'experiences-0-start_year': '2006',
        }
        for name in ('institution', 'state', 'bio', 'teaching', 'specializations', 'qualifications', 'experience',
                     'certificates', 'connections', 'updates'):
            data[f'{name}_visibility'] = PUBLIC
        data['email_visibility'] = data['phone_visibility'] = PRIVATE
        data.update(overrides)
        return data

    def test_saving_the_whole_profile(self):
        response = self.client.post(reverse('profiles:edit'), self.form_data(photo=image_upload()))
        self.assertEqual(response.status_code, 302)
        profile = Profile.objects.get(pk=self.profile.pk)
        self.assertEqual(profile.username, 'ngozi')
        self.assertEqual(profile.teaching_level_list, ['primary', 'tertiary'])
        self.assertEqual(profile.specializations, 'Phonics, phonics, ESP')
        self.assertEqual(profile.qualifications.get().title, 'B.A. (Ed) English')
        self.assertIsNone(profile.experiences.get().end_year)
        # Stored resized, not at the uploaded 2400px.
        with Image.open(profile.photo.path) as stored:
            self.assertLessEqual(max(stored.size), 600)
        self.assertEqual(profile.completeness(), (100, []))

    def test_reserved_and_taken_usernames_are_refused(self):
        Profile.for_user(self.make_user('other@example.com', 'Taken', 'Name'))
        for bad in ('feed', 'taken-name', 'No Spaces', 'ab'):
            response = self.client.post(reverse('profiles:edit'), self.form_data(username=bad))
            self.assertEqual(response.status_code, 200, bad)
            self.assertIn('username', response.inertia['props']['errors'], bad)

    def test_a_non_image_is_refused(self):
        fake = SimpleUploadedFile('photo.jpg', b'not an image', content_type='image/jpeg')
        response = self.client.post(reverse('profiles:edit'), self.form_data(photo=fake))
        self.assertIn('photo', response.inertia['props']['errors'])

    def test_publish_and_unpublish(self):
        self.client.post(reverse('profiles:set_published'), {'publish': '1'})
        self.assertTrue(Profile.objects.get(pk=self.profile.pk).is_published)
        self.client.post(reverse('profiles:set_published'), {'publish': '0'})
        self.assertFalse(Profile.objects.get(pk=self.profile.pk).is_published)


class CompletenessTests(NetworkTestCase):
    """PR-7."""

    def test_an_empty_profile_lists_what_to_do(self):
        profile = Profile.for_user(self.make_user('n@example.com'))
        percent, missing = profile.completeness()
        self.assertEqual(percent, 0)
        self.assertIn('Add a profile photo', missing)


class ConnectionTests(NetworkTestCase):
    """PR-6, PR-10."""

    def setUp(self):
        super().setUp()
        self.ngozi_user = self.make_user('n@example.com')
        self.ade_user = self.make_user('a@example.com', 'Ade', 'Bello')
        self.ngozi = self.published(self.ngozi_user)
        self.ade = self.published(self.ade_user)

    def test_request_notifies_and_emails_then_accepting_connects(self):
        connection = services.request_connection(self.ngozi_user, self.ade)
        self.assertEqual(connection.status, Connection.PENDING)
        self.assertEqual(Notification.objects.get(user=self.ade_user).kind, Notification.CONNECTION_REQUEST)
        self.assertEqual(mail.outbox[0].to, ['a@example.com'])

        self.client.force_login(self.ade_user)
        self.client.post(reverse('profiles:respond', args=[connection.pk]), {'accept': '1'})
        self.assertEqual(services.connection_count(self.ngozi_user), 1)
        self.assertTrue(Notification.objects.filter(user=self.ngozi_user, kind=Notification.CONNECTION_ACCEPTED).exists())
        self.assertEqual(mail.outbox[-1].to, ['n@example.com'])

    def test_asking_back_accepts(self):
        services.request_connection(self.ngozi_user, self.ade)
        connection = services.request_connection(self.ade_user, self.ngozi)
        self.assertEqual(connection.status, Connection.ACCEPTED)
        self.assertEqual(Connection.objects.count(), 1)

    def test_decline_then_no_immediate_resend(self):
        connection = services.request_connection(self.ngozi_user, self.ade)
        services.respond(connection, self.ade_user, accept=False)
        with self.assertRaises(services.NetworkError):
            services.request_connection(self.ngozi_user, self.ade)
        Connection.objects.filter(pk=connection.pk).update(responded_at=timezone.now() - timedelta(days=31))
        self.assertEqual(services.request_connection(self.ngozi_user, self.ade).status, Connection.PENDING)

    def test_only_the_recipient_can_respond(self):
        connection = services.request_connection(self.ngozi_user, self.ade)
        with self.assertRaises(services.NetworkError):
            services.respond(connection, self.ngozi_user, accept=True)

    def test_remove(self):
        connection = services.request_connection(self.ngozi_user, self.ade)
        services.respond(connection, self.ade_user, accept=True)
        self.client.force_login(self.ngozi_user)
        self.client.post(reverse('profiles:disconnect', args=[self.ade.username]))
        self.assertFalse(Connection.objects.exists())

    def test_an_unpublished_member_cannot_connect(self):
        loner = self.make_user('l@example.com', 'Lone', 'Member')
        Profile.for_user(loner)
        with self.assertRaises(services.NetworkError):
            services.request_connection(loner, self.ade)

    def test_requests_are_rate_limited(self):
        settings = NetworkSettings.load()
        settings.daily_connection_requests = 1
        settings.save()
        services.request_connection(self.ngozi_user, self.ade)
        third = self.published(self.make_user('t@example.com', 'Tolu', 'Ade'))
        with self.assertRaisesMessage(services.NetworkError, 'limit'):
            services.request_connection(self.ngozi_user, third)

    def test_notifications_page_marks_read_and_badge_counts(self):
        services.request_connection(self.ngozi_user, self.ade)
        self.client.force_login(self.ade_user)
        self.assertEqual(self.client.get(reverse('profiles:directory')).context['network_unread'], 1)
        self.client.get(reverse('profiles:notifications'))
        self.assertEqual(services.unread_count(self.ade_user), 0)


class UpdateTests(NetworkTestCase):
    """PR-8."""

    def setUp(self):
        super().setUp()
        self.ngozi_user = self.make_user('n@example.com')
        self.ade_user = self.make_user('a@example.com', 'Ade', 'Bello')
        self.stranger_user = self.make_user('s@example.com', 'Sam', 'Stranger')
        for user in (self.ngozi_user, self.ade_user, self.stranger_user):
            self.published(user)
        connection = services.request_connection(self.ngozi_user, self.ade_user.profile)
        services.respond(connection, self.ade_user, accept=True)

    def test_the_feed_shows_my_and_my_connections_updates(self):
        mine = services.post_update(self.ngozi_user, 'My idea')
        theirs = services.post_update(self.ade_user, 'Ade shares a resource', link='https://example.org/r')
        stranger = services.post_update(self.stranger_user, 'Not connected')
        self.assertEqual(list(services.feed_for(self.ngozi_user, services.FEED_NETWORK)), [theirs, mine])
        # The default feed, like a professional network's, is everyone's.
        self.assertEqual(list(services.feed_for(self.ngozi_user)), [stranger, theirs, mine])

    def test_posting_through_the_page_with_an_image(self):
        self.client.force_login(self.ngozi_user)
        self.client.post(reverse('profiles:feed'), {'text': 'Workshop photos', 'image': image_upload(), 'link': ''})
        update = Update.objects.get()
        with Image.open(update.image.path) as stored:
            self.assertLessEqual(max(stored.size), 1600)

    def test_only_web_links_are_accepted(self):
        self.client.force_login(self.ngozi_user)
        response = self.client.post(reverse('profiles:feed'), {'text': 'x', 'link': 'javascript:alert(1)'})
        self.assertIn('link', response.inertia['props']['errors'])
        self.assertFalse(Update.objects.exists())

    def test_hidden_and_suspended_updates_disappear(self):
        hidden = services.post_update(self.ade_user, 'Hidden one')
        Update.objects.filter(pk=hidden.pk).update(is_hidden=True)
        services.post_update(self.ade_user, 'Visible one')
        self.assertEqual([u.text for u in services.feed_for(self.ngozi_user)], ['Visible one'])
        self.ade_user.profile.suspend('test')
        self.assertEqual(list(services.feed_for(self.ngozi_user)), [])

    def test_approval_when_switched_on(self):
        settings = NetworkSettings.load()
        settings.updates_need_approval = True
        settings.save()
        update = services.post_update(self.ade_user, 'Needs approval')
        self.assertFalse(update.is_approved)
        self.assertEqual(list(services.feed_for(self.ngozi_user)), [])

    def test_updates_show_on_the_profile(self):
        services.post_update(self.ade_user, 'Public thought')
        self.assertContains(self.client.get(self.ade_user.profile.get_absolute_url()), 'Public thought')

    def test_only_the_author_deletes(self):
        update = services.post_update(self.ade_user, 'Mine')
        self.client.force_login(self.ngozi_user)
        self.assertEqual(self.client.post(reverse('profiles:delete_update', args=[update.pk])).status_code, 404)
        self.client.force_login(self.ade_user)
        self.client.post(reverse('profiles:delete_update', args=[update.pk]))
        self.assertFalse(Update.objects.exists())


class ModerationTests(NetworkTestCase):
    """PR-11: report, and the admin queue that acts on reports."""

    def setUp(self):
        super().setUp()
        self.reporter = self.make_user('r@example.com', 'Rita', 'Reporter')
        self.author = self.make_user('a@example.com', 'Ade', 'Bello')
        self.published(self.reporter)
        self.profile = self.published(self.author)
        self.update = services.post_update(self.author, 'Buy cheap essays here')
        self.admin = CustomUser.objects.create_superuser(email='admin@example.com', password='pw-for-tests-only')

    def test_reporting_an_update_through_the_page(self):
        self.client.force_login(self.reporter)
        self.client.post(reverse('profiles:report', args=['update', self.update.pk]), {'reason': Report.SPAM})
        report = Report.objects.get()
        self.assertEqual((report.update, report.status), (self.update, Report.OPEN))

    def test_admin_hides_the_update_from_the_queue(self):
        report = services.report(self.reporter, reason=Report.SPAM, update=self.update)
        self.client.force_login(self.admin)
        self.client.post(reverse('admin:profiles_report_changelist'), {
            'action': 'hide_update', '_selected_action': [report.pk],
        })
        self.update.refresh_from_db()
        report.refresh_from_db()
        self.assertTrue(self.update.is_hidden)
        self.assertEqual((report.status, report.handled_by), (Report.ACTIONED, self.admin))

    def test_admin_suspends_the_member(self):
        report = services.report(self.reporter, reason=Report.IMPERSONATION, profile=self.profile)
        self.client.force_login(self.admin)
        self.client.post(reverse('admin:profiles_report_changelist'), {
            'action': 'suspend_profile', '_selected_action': [report.pk],
        })
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.is_suspended)
        with self.assertRaises(services.NetworkError):
            services.post_update(self.author, 'Back again')

    def test_you_cannot_report_yourself(self):
        with self.assertRaises(services.NetworkError):
            services.report(self.author, reason=Report.SPAM, update=self.update)


class PrivacyTests(NetworkTestCase):
    def test_a_deletion_request_unpublishes_and_is_recorded(self):
        user = self.make_user('n@example.com')
        profile = self.published(user)
        self.client.force_login(user)
        self.client.post(reverse('profiles:privacy'), {'reason': 'Retiring', 'confirm': 'on'})
        self.assertEqual(DeletionRequest.objects.get().email, 'n@example.com')
        self.assertFalse(Profile.objects.get(pk=profile.pk).is_published)

    def test_the_pages_need_sign_in(self):
        for name in ('profiles:edit', 'profiles:feed', 'profiles:connections', 'profiles:privacy',
                     'profiles:notifications'):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)


class EProfileEditorTests(NetworkTestCase):
    """The redesigned editor (2026-12-02): same fields, new presentation."""

    def test_every_privacy_setting_appears_in_a_group(self):
        from .forms import VISIBILITY_FIELDS, ProfileForm

        form = ProfileForm(instance=Profile.for_user(self.make_user('g@example.com')))
        grouped = [field.name for _, _, fields in form.visibility_groups for field in fields]
        self.assertCountEqual(grouped, [name for name, _ in VISIBILITY_FIELDS])

    def test_the_editor_renders_its_controls(self):
        user = self.make_user('e@example.com')
        self.client.force_login(user)
        from .forms import VISIBILITY_FIELDS

        page = self.client.get(reverse('profiles:edit')).inertia
        self.assertEqual(page['component'], 'Profiles/Edit')
        props = page['props']
        self.assertEqual(props['maxEntries'], {'qualifications': 20, 'experiences': 30})
        self.assertIn({'value': 'members', 'label': 'Members only'}, props['visibilityChoices'])
        grouped = [f['name'] for group in props['visibilityGroups'] for f in group['fields']]
        self.assertCountEqual(grouped, [name for name, _ in VISIBILITY_FIELDS])

    def test_a_bad_address_is_explained_in_plain_words(self):
        user = self.make_user('a@example.com')
        self.client.force_login(user)
        data = {'username': 'Bad Name!', 'institution_visibility': 'public', 'state_visibility': 'public',
                'bio_visibility': 'public', 'teaching_visibility': 'public', 'specializations_visibility': 'public',
                'qualifications_visibility': 'public', 'experience_visibility': 'public',
                'certificates_visibility': 'public', 'connections_visibility': 'members',
                'updates_visibility': 'public', 'email_visibility': 'private', 'phone_visibility': 'private',
                'qualifications-TOTAL_FORMS': '0', 'qualifications-INITIAL_FORMS': '0',
                'experiences-TOTAL_FORMS': '0', 'experiences-INITIAL_FORMS': '0'}
        errors = self.client.post(reverse('profiles:edit'), data).inertia['props']['errors']
        self.assertIn('Use 3–40 lowercase letters', errors['username'])
        self.assertNotIn('slug', errors['username'])

    def test_the_navbar_calls_it_eprofiles(self):
        # The React header names the section; this page is React, so check the shared header's source.
        from pathlib import Path
        layout = Path(__file__).resolve().parent.parent / 'frontend' / 'src' / 'layouts' / 'SiteLayout.jsx'
        self.assertIn("label: 'eProfiles'", layout.read_text())


class FeedTests(NetworkTestCase):
    """The professional feed (2026-12-02): who sees what, reactions, comments (PR-9)."""

    def setUp(self):
        super().setUp()
        self.ngozi = self.make_user('n@example.com')
        self.ade = self.make_user('a@example.com', 'Ade', 'Bello')
        self.guest = self.make_user('g@example.com', 'Gina', 'Guest', member=False)
        for user in (self.ngozi, self.ade):
            self.published(user)
        Profile.for_user(self.guest)
        self.post = services.post_update(self.ade, 'A phonics resource for colleagues')

    def test_eprofiles_opens_on_the_feed_for_members_and_the_directory_for_visitors(self):
        self.assertEqual(self.client.get(reverse('profiles:home')).inertia['component'], 'Profiles/Directory')
        self.client.force_login(self.ngozi)
        page = self.client.get(reverse('profiles:home')).inertia
        self.assertEqual(page['component'], 'Profiles/Feed')
        self.assertIn('A phonics resource for colleagues', [post['text'] for post in page['props']['posts']])
        self.assertTrue(page['props']['canPost'])

    def test_each_authors_updates_setting_is_respected(self):
        Profile.objects.filter(user=self.ade).update(updates_visibility='members')
        self.assertIn(self.post, services.feed_for(self.ngozi))
        self.assertNotIn(self.post, services.feed_for(self.guest))          # not a current member
        Profile.objects.filter(user=self.ade).update(updates_visibility='private')
        self.assertNotIn(self.post, services.feed_for(self.ngozi))
        self.assertIn(self.post, services.feed_for(self.ade))               # always your own

    def test_reacting_sets_changes_and_removes_and_tells_the_author_once(self):
        self.assertEqual(services.react(self.ngozi, self.post, 'like'), 'like')
        self.assertEqual(services.react(self.ngozi, self.post, 'celebrate'), 'celebrate')
        self.assertEqual(self.post.reactions.get().kind, 'celebrate')
        self.assertIsNone(services.react(self.ngozi, self.post, 'celebrate'))
        self.assertFalse(self.post.reactions.exists())
        self.assertEqual(Notification.objects.filter(user=self.ade, kind=Notification.REACTION).count(), 1)

    def test_reacting_through_the_page_answers_json(self):
        self.client.force_login(self.ngozi)
        body = self.client.post(reverse('profiles:react', args=[self.post.pk]), {'kind': 'insightful'},
                                HTTP_ACCEPT='application/json').json()
        self.assertEqual((body['mine'], body['top'], body['total']), ('insightful', ['insightful'], 1))

    def test_unpublished_members_cannot_react_or_comment(self):
        self.client.force_login(self.guest)
        self.client.post(reverse('profiles:react', args=[self.post.pk]), {'kind': 'like'})
        self.client.post(reverse('profiles:comment', args=[self.post.pk]), {'text': 'Hello'})
        self.assertFalse(self.post.reactions.exists())
        self.assertFalse(self.post.comments.exists())

    def test_commenting_shows_on_the_post_and_notifies_the_author(self):
        self.client.force_login(self.ngozi)
        body = self.client.post(reverse('profiles:comment', args=[self.post.pk]), {'text': 'Thank you, very useful!'},
                                HTTP_ACCEPT='application/json').json()
        self.assertEqual(body['total'], 1)
        self.assertEqual(body['comment']['text'], 'Thank you, very useful!')
        self.assertTrue(body['comment']['canDelete'])
        page = self.client.get(self.post.get_absolute_url())
        self.assertEqual([c['text'] for c in page.inertia['props']['post']['comments']], ['Thank you, very useful!'])
        self.assertTrue(Notification.objects.filter(user=self.ade, kind=Notification.COMMENT).exists())

    def test_the_post_author_may_remove_a_comment_and_others_may_report_it(self):
        comment = services.add_comment(self.ngozi, self.post, 'Off-topic remark')
        services.report(self.ade, reason='spam', comment=comment)
        self.assertEqual(comment.reports.count(), 1)
        services.delete_comment(self.ade, comment)
        self.assertFalse(Comment.objects.exists())

    def test_strangers_cannot_delete_comments(self):
        comment = services.add_comment(self.ade, self.post, 'Mine')
        other = self.make_user('o@example.com', 'Ola', 'Other')
        with self.assertRaises(services.NetworkError):
            services.delete_comment(other, comment)

    def test_a_public_post_has_a_shareable_page_and_a_private_one_does_not(self):
        self.assertContains(self.client.get(self.post.get_absolute_url()), 'og:title')
        Profile.objects.filter(user=self.ade).update(updates_visibility='private')
        self.assertEqual(self.client.get(self.post.get_absolute_url()).status_code, 404)

    def test_show_more_returns_just_the_next_cards(self):
        for n in range(16):
            Update.objects.create(author=self.ngozi, text=f'Post {n}')
        self.client.force_login(self.ngozi)
        part = self.client.get(reverse('profiles:home'), {'page': 2, 'partial': 1}).json()
        self.assertEqual(len(part['posts']), 2)   # 18 posts in all: 15 on page one
        self.assertIsNone(part['nextPage'])

    def test_return_addresses_stay_on_this_site(self):
        self.client.force_login(self.ngozi)
        response = self.client.post(reverse('profiles:react', args=[self.post.pk]),
                                    {'kind': 'like', 'next': 'https://evil.example/'})
        self.assertEqual(response['Location'], self.post.get_absolute_url())


class NetworkPagesTests(NetworkTestCase):
    """Directory and My network in the eProfiles design (2026-12-02)."""

    def setUp(self):
        super().setUp()
        self.ngozi = self.make_user('n@example.com')
        self.ade = self.make_user('a@example.com', 'Ade', 'Bello')
        self.kemi = self.make_user('k@example.com', 'Kemi', 'Lawal')
        for user in (self.ngozi, self.ade, self.kemi):
            self.published(user, institution='Queen Amina College')
        services.request_connection(self.ade, self.ngozi.profile)            # Ade asks Ngozi
        self.client.force_login(self.ngozi)

    def cards(self, page):
        users = {p.username: p.user_id for p in Profile.objects.all()}
        return {users[p['username']]: (p['connection'] or None, p['isMe']) for p in page.inertia['props']['people']}

    def test_directory_cards_know_the_connection_state(self):
        page = self.client.get(reverse('profiles:directory'))
        cards = self.cards(page)
        self.assertEqual(cards[self.ade.pk][0], 'received')
        self.assertEqual(cards[self.kemi.pk][0], None)
        self.assertTrue(cards[self.ngozi.pk][1])

    def test_cards_hide_an_institution_kept_from_this_viewer(self):
        Profile.objects.filter(user=self.kemi).update(institution_visibility='members')
        self.client.logout()
        page = self.client.get(reverse('profiles:directory'))
        username = Profile.objects.get(user=self.kemi).username
        kemi = next(p for p in page.inertia['props']['people'] if p['username'] == username)
        self.assertEqual(kemi['institution'], '')

    def test_my_network_opens_on_invitations_when_some_are_waiting(self):
        props = self.client.get(reverse('profiles:connections')).inertia['props']
        self.assertEqual(props['tab'], 'invitations')
        self.assertEqual([p['name'] for p in props['incoming']], ['Ade Bello'])

    def test_accepting_returns_to_the_page_it_came_from(self):
        connection = Connection.objects.get(requester=self.ade)
        response = self.client.post(reverse('profiles:respond', args=[connection.pk]),
                                    {'accept': '1', 'next': reverse('profiles:directory') + '?state=KD'})
        self.assertEqual(response['Location'], reverse('profiles:directory') + '?state=KD')
        props = self.client.get(reverse('profiles:connections')).inertia['props']
        self.assertEqual(props['tab'], 'connections')
        self.assertEqual([p['username'] for p in props['connected']], [Profile.objects.get(user=self.ade).username])


class ReactPropsPrivacyTests(NetworkTestCase):
    """The React pages receive JSON: hidden fields must not be in it at all."""

    def setUp(self):
        super().setUp()
        self.owner = self.make_user('hidden@example.com', 'Hauwa', 'Musa')
        self.profile = self.published(
            self.owner, institution='Queen Amina College', institution_visibility='private',
            phone='08031234567', phone_visibility='members', bio='Teaches drama.', bio_visibility='private',
        )

    def test_a_visitor_gets_none_of_the_hidden_fields(self):
        response = self.client.get(self.profile.get_absolute_url())
        props = response.inertia['props']['profile']
        self.assertEqual((props['institution'], props['phone'], props['bio'], props['email']), ('', '', '', ''))
        html = response.content.decode()
        for secret in ('Queen Amina College', '08031234567', 'Teaches drama', 'hidden@example.com'):
            self.assertNotIn(secret, html)

    def test_a_member_sees_members_fields_but_not_private_ones(self):
        self.client.force_login(self.make_user('m@example.com', 'Ade'))
        props = self.client.get(self.profile.get_absolute_url()).inertia['props']['profile']
        self.assertEqual(props['phone'], '08031234567')
        self.assertEqual(props['institution'], '')

    def test_the_owner_sees_everything_with_visibility_chips(self):
        self.client.force_login(self.owner)
        props = self.client.get(self.profile.get_absolute_url()).inertia['props']
        self.assertEqual(props['profile']['institution'], 'Queen Amina College')
        self.assertEqual(props['chips']['bio']['value'], 'private')


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', SITE_URL='https://eltan.test')
class MessagingTests(NetworkTestCase):
    """One-to-one messages between members, LinkedIn style."""

    def setUp(self):
        super().setUp()
        folder = tempfile.mkdtemp(prefix='eltan-messages-tests-')
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        override = override_settings(MESSAGES_PRIVATE_ROOT=folder)
        override.enable()
        self.addCleanup(override.disable)
        self.ngozi = self.make_user('ngozi@example.com')
        self.ngozi_profile = self.published(self.ngozi)
        self.tunde = self.make_user('tunde@example.com', 'Tunde', 'Adeyemi')
        self.tunde_profile = self.published(self.tunde)

    def send(self, sender, profile, body='Hello', **extra):
        self.client.force_login(sender)
        return self.client.post(reverse('profiles:compose', args=[profile.username]), {'body': body, **extra},
                                HTTP_ACCEPT='application/json')

    def test_a_member_starts_a_conversation_and_the_other_reads_and_replies(self):
        from .models import Conversation
        response = self.send(self.ngozi, self.tunde_profile, 'Could we share reading-circle materials?')
        self.assertEqual(response.status_code, 200)
        conversation = Conversation.objects.get()
        url = reverse('profiles:conversation', args=[conversation.pk])
        self.assertEqual(response.json()['conversationUrl'], url)

        self.client.force_login(self.tunde)
        self.assertEqual(self.client.get(reverse('dash')).inertia['props']['auth']['user']['unreadMessages'], 1)
        inbox = self.client.get(reverse('profiles:messages')).inertia['props']['conversations']
        self.assertEqual((inbox[0]['title'], inbox[0]['unread']), ('Ngozi Okafor', True))
        thread = self.client.get(url).inertia['props']['thread']
        self.assertEqual([m['body'] for m in thread['messages']], ['Could we share reading-circle materials?'])
        self.assertEqual(self.client.get(reverse('dash')).inertia['props']['auth']['user']['unreadMessages'], 0)

        reply = self.client.post(url, {'body': 'Yes, gladly.'}, HTTP_ACCEPT='application/json')
        self.assertTrue(reply.json()['message']['mine'])
        self.client.force_login(self.ngozi)
        updates = self.client.get(reverse('profiles:message_updates'),
                                  {'conversation': conversation.pk, 'after': thread['messages'][0]['id'], 'visible': '1'}).json()
        self.assertEqual([m['body'] for m in updates['thread']['messages']], ['Yes, gladly.'])
        self.assertIsNotNone(updates['thread']['readers'][0]['readAt'])

    def test_one_email_per_unread_stretch(self):
        mail.outbox = []
        self.send(self.ngozi, self.tunde_profile, 'One')
        self.send(self.ngozi, self.tunde_profile, 'Two')
        self.assertEqual([m.subject for m in mail.outbox], ['New message from Ngozi Okafor'])
        from .models import Conversation
        self.client.force_login(self.tunde)
        self.client.get(reverse('profiles:conversation', args=[Conversation.objects.get().pk]))
        self.send(self.ngozi, self.tunde_profile, 'Three')
        self.assertEqual(len(mail.outbox), 2)

        self.tunde_profile.message_emails = False
        self.tunde_profile.save()
        self.client.force_login(self.tunde)
        self.client.get(reverse('profiles:conversation', args=[Conversation.objects.get().pk]))
        self.send(self.ngozi, self.tunde_profile, 'Four')
        self.assertEqual(len(mail.outbox), 2)

    def test_connections_only_until_they_reply(self):
        from .models import Connection
        self.tunde_profile.message_privacy = Profile.MESSAGES_FROM_CONNECTIONS
        self.tunde_profile.save()
        refused = self.send(self.ngozi, self.tunde_profile)
        self.assertEqual(refused.status_code, 400)
        self.assertIn('connections only', refused.json()['error'])

        Connection.objects.create(requester=self.ngozi, recipient=self.tunde, status=Connection.ACCEPTED)
        self.assertEqual(self.send(self.ngozi, self.tunde_profile).status_code, 200)
        self.assertEqual(self.send(self.tunde, self.ngozi_profile, 'Hi back').status_code, 200)
        # Once Tunde has replied, the conversation stays open even if they disconnect.
        Connection.objects.all().delete()
        self.assertEqual(self.send(self.ngozi, self.tunde_profile, 'Thanks').status_code, 200)

    def test_guests_and_unpublished_profiles_cannot_send_but_can_read(self):
        guest = self.make_user('guest@example.com', 'Tolu', 'Ade', member=False)
        Profile.for_user(guest)
        response = self.send(guest, self.tunde_profile)
        self.assertEqual(response.status_code, 400)
        self.assertIn('for ELTAN members', response.json()['error'])

        quiet = self.make_user('quiet@example.com', 'Ada', 'Obi')
        Profile.for_user(quiet)
        self.assertIn('Publish your eProfile', self.send(quiet, self.tunde_profile).json()['error'])

    def test_blocking_stops_both_ways_quietly(self):
        self.send(self.ngozi, self.tunde_profile)
        self.client.force_login(self.tunde)
        self.client.post(reverse('profiles:block', args=[self.ngozi_profile.username]))
        self.assertIn('cannot message', self.send(self.ngozi, self.tunde_profile).json()['error'])
        self.assertIn('cannot message', self.send(self.tunde, self.ngozi_profile).json()['error'])
        self.client.force_login(self.tunde)
        self.client.post(reverse('profiles:block', args=[self.ngozi_profile.username]), {'unblock': '1'})
        self.assertEqual(self.send(self.ngozi, self.tunde_profile).status_code, 200)

    def test_only_the_two_people_see_a_conversation_or_its_files(self):
        from .models import Conversation, Message
        self.send(self.ngozi, self.tunde_profile, 'Notes attached',
                  attachment=SimpleUploadedFile('notes.pdf', b'%PDF-1.4 notes', content_type='application/pdf'))
        conversation = Conversation.objects.get()
        message = Message.objects.get()
        file_url = reverse('profiles:message_file', args=[message.pk])
        self.client.force_login(self.tunde)
        self.assertEqual(b''.join(self.client.get(file_url).streaming_content), b'%PDF-1.4 notes')

        outsider = self.make_user('out@example.com', 'Bola', 'Ogun')
        self.client.force_login(outsider)
        self.assertEqual(self.client.get(reverse('profiles:conversation', args=[conversation.pk])).status_code, 404)
        self.assertEqual(self.client.get(file_url).status_code, 404)
        self.assertEqual(self.client.get(reverse('profiles:messages')).inertia['props']['conversations'], [])

    def test_unsafe_attachments_are_refused(self):
        response = self.send(self.ngozi, self.tunde_profile, 'x',
                             attachment=SimpleUploadedFile('run.exe', b'MZ', content_type='application/octet-stream'))
        self.assertEqual(response.status_code, 400)

    def test_unsend_within_the_hour_and_reported_messages_are_kept_for_moderators(self):
        from .models import Message, Report
        self.send(self.ngozi, self.tunde_profile, 'Oops')
        message = Message.objects.get()
        self.client.force_login(self.ngozi)
        self.assertEqual(self.client.post(reverse('profiles:unsend_message', args=[message.pk])).status_code, 200)
        message.refresh_from_db()
        self.assertEqual((message.body, message.is_deleted), ('', True))

        self.send(self.ngozi, self.tunde_profile, 'Something rude')
        rude = Message.objects.latest('pk')
        self.client.force_login(self.tunde)
        self.client.post(reverse('profiles:report_message', args=[rude.pk]), {'reason': 'harassment'})
        self.assertEqual(Report.objects.get().message, rude)
        self.client.force_login(self.ngozi)
        self.client.post(reverse('profiles:unsend_message', args=[rude.pk]))
        rude.refresh_from_db()
        self.assertEqual((rude.body, rude.is_deleted), ('Something rude', True))

        Message.objects.filter(pk=rude.pk).update(deleted_at=None, created_at=timezone.now() - timedelta(hours=2))
        late = self.client.post(reverse('profiles:unsend_message', args=[rude.pk]))
        self.assertEqual(late.status_code, 400)

    def test_archive_and_delete_are_for_one_side_only(self):
        from .models import Conversation
        self.send(self.ngozi, self.tunde_profile, 'Hello')
        conversation = Conversation.objects.get()
        self.client.force_login(self.tunde)
        self.client.post(reverse('profiles:archive_conversation', args=[conversation.pk]))
        self.assertEqual(self.client.get(reverse('profiles:messages')).inertia['props']['conversations'], [])
        archived = self.client.get(reverse('profiles:messages'), {'archived': '1'}).inertia['props']['conversations']
        self.assertEqual(len(archived), 1)
        # A new message brings it back to the inbox.
        self.send(self.ngozi, self.tunde_profile, 'Again')
        self.client.force_login(self.tunde)
        self.assertEqual(len(self.client.get(reverse('profiles:messages')).inertia['props']['conversations']), 1)

        self.client.post(reverse('profiles:clear_conversation', args=[conversation.pk]))
        self.assertEqual(self.client.get(reverse('profiles:messages')).inertia['props']['conversations'], [])
        self.client.force_login(self.ngozi)
        thread = self.client.get(reverse('profiles:conversation', args=[conversation.pk])).inertia['props']['thread']
        self.assertEqual(len(thread['messages']), 2)

    def test_the_profile_offers_a_message_button(self):
        self.client.force_login(self.ngozi)
        props = self.client.get(self.tunde_profile.get_absolute_url()).inertia['props']
        self.assertEqual(props['messageUrl'], reverse('profiles:compose', args=[self.tunde_profile.username]))
        self.assertIsNone(self.client.get(self.ngozi_profile.get_absolute_url()).inertia['props']['messageUrl'])

    def test_messaging_settings_are_saved_from_the_privacy_page(self):
        self.client.force_login(self.tunde)
        self.client.post(reverse('profiles:privacy'), {'section': 'messaging', 'message_privacy': 'connections',
                                                       'message_emails': '0'})
        self.tunde_profile.refresh_from_db()
        self.assertEqual((self.tunde_profile.message_privacy, self.tunde_profile.message_emails), ('connections', False))


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', SITE_URL='https://eltan.test')
class GroupMessagingTests(NetworkTestCase):
    """Group conversations, and the "is typing" indicator."""

    def setUp(self):
        super().setUp()
        folder = tempfile.mkdtemp(prefix='eltan-messages-tests-')
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        override = override_settings(MESSAGES_PRIVATE_ROOT=folder)
        override.enable()
        self.addCleanup(override.disable)
        self.ngozi = self.make_user('ngozi@example.com')
        self.tunde = self.make_user('tunde@example.com', 'Tunde', 'Adeyemi')
        self.halima = self.make_user('halima@example.com', 'Halima', 'Sani')
        self.bola = self.make_user('bola@example.com', 'Bola', 'Ogun')
        for user in (self.ngozi, self.tunde, self.halima, self.bola):
            self.published(user)

    def start(self, creator, people, title='Reading circles', body='Welcome, everyone'):
        self.client.force_login(creator)
        response = self.client.post(reverse('profiles:new_group'), {
            'people': [p.pk for p in people], 'title': title, 'body': body}, HTTP_ACCEPT='application/json')
        return response

    def thread(self, user, conversation):
        self.client.force_login(user)
        return self.client.get(reverse('profiles:conversation', args=[conversation.pk])).inertia['props']['thread']

    def test_a_group_is_started_and_everyone_reads_and_writes(self):
        from .models import Conversation
        mail.outbox = []
        response = self.start(self.ngozi, [self.tunde, self.halima])
        self.assertEqual(response.status_code, 200, response.content)
        group = Conversation.objects.get(is_group=True)
        self.assertEqual(sorted(m.subject for m in mail.outbox),
                         ['New message from Ngozi Okafor in “Reading circles”'] * 2)

        thread = self.thread(self.tunde, group)
        self.assertEqual((thread['isGroup'], thread['title']), (True, 'Reading circles'))
        self.assertEqual([m['body'] for m in thread['messages']], ['Ngozi Okafor started the group', 'Welcome, everyone'])
        self.assertTrue(thread['messages'][0]['system'])
        self.assertEqual(thread['messages'][1]['sender']['name'], 'Ngozi Okafor')
        self.assertEqual({m['name'] for m in thread['members']}, {'Ngozi Okafor', 'Tunde Adeyemi', 'Halima Sani'})

        self.client.post(reverse('profiles:conversation', args=[group.pk]), {'body': 'Thanks!'}, HTTP_ACCEPT='application/json')
        self.client.force_login(self.halima)
        inbox = self.client.get(reverse('profiles:messages')).inertia['props']['conversations']
        self.assertEqual((inbox[0]['title'], inbox[0]['preview'], inbox[0]['unread']), ('Reading circles', 'Tunde: Thanks!', True))

    def test_a_group_needs_two_others_and_respects_privacy_and_blocks(self):
        self.assertIn('at least two', self.start(self.ngozi, [self.tunde]).json()['error'])
        halima = Profile.objects.get(user=self.halima)
        halima.message_privacy = Profile.MESSAGES_FROM_CONNECTIONS
        halima.save()
        self.assertIn('connections only', self.start(self.ngozi, [self.tunde, self.halima]).json()['error'])
        from .models import Block
        Block.objects.create(blocker=self.bola, blocked=self.ngozi)
        self.assertIn('cannot message', self.start(self.ngozi, [self.tunde, self.bola]).json()['error'])

    def test_people_join_and_leave_and_see_only_their_part(self):
        from .models import Conversation
        self.start(self.ngozi, [self.tunde, self.halima], body='Before Bola')
        group = Conversation.objects.get(is_group=True)
        self.client.force_login(self.tunde)
        self.client.post(reverse('profiles:group_add', args=[group.pk]), {'people': [self.bola.pk]})
        bola_view = [m['body'] for m in self.thread(self.bola, group)['messages']]
        self.assertEqual(bola_view, ['Tunde Adeyemi added Bola Ogun'])

        self.client.force_login(self.halima)
        self.client.post(reverse('profiles:group_leave', args=[group.pk]))
        self.client.force_login(self.ngozi)
        self.client.post(reverse('profiles:conversation', args=[group.pk]), {'body': 'After Halima left'},
                         HTTP_ACCEPT='application/json')
        halima_view = self.thread(self.halima, group)
        self.assertNotIn('After Halima left', [m['body'] for m in halima_view['messages']])
        self.assertFalse(halima_view['canSend'])
        self.client.force_login(self.halima)
        self.assertEqual(self.client.get(reverse('dash')).inertia['props']['auth']['user']['unreadMessages'], 0)

    def test_only_admins_remove_people_and_admin_passes_on(self):
        from .models import Conversation, Participant
        self.start(self.ngozi, [self.tunde, self.halima])
        group = Conversation.objects.get(is_group=True)
        self.client.force_login(self.tunde)
        self.client.post(reverse('profiles:group_remove', args=[group.pk, self.halima.pk]))
        self.assertTrue(group.is_active_member(self.halima))

        self.client.force_login(self.ngozi)
        self.client.post(reverse('profiles:group_remove', args=[group.pk, self.halima.pk]))
        self.assertFalse(group.is_active_member(self.halima))
        self.client.post(reverse('profiles:group_leave', args=[group.pk]))
        self.assertTrue(Participant.objects.get(conversation=group, user=self.tunde).is_admin)

    def test_renaming_is_announced(self):
        from .models import Conversation
        self.start(self.ngozi, [self.tunde, self.halima], title='')
        group = Conversation.objects.get(is_group=True)
        self.assertEqual(self.thread(self.ngozi, group)['title'], 'Halima, Tunde')
        self.client.force_login(self.tunde)
        self.client.post(reverse('profiles:group_rename', args=[group.pk]), {'title': 'Kano SIG'})
        thread = self.thread(self.ngozi, group)
        self.assertEqual(thread['title'], 'Kano SIG')
        self.assertEqual(thread['messages'][-1]['body'], 'Tunde Adeyemi named the group “Kano SIG”')

    def test_outsiders_cannot_open_a_group_or_its_files(self):
        from .models import Conversation
        self.start(self.ngozi, [self.tunde, self.halima])
        group = Conversation.objects.get(is_group=True)
        self.client.force_login(self.bola)
        self.assertEqual(self.client.get(reverse('profiles:conversation', args=[group.pk])).status_code, 404)
        response = self.client.post(reverse('profiles:conversation', args=[group.pk]), {'body': 'x'},
                                    HTTP_ACCEPT='application/json')
        self.assertEqual(response.status_code, 404)

    def test_typing_shows_for_a_few_seconds(self):
        from .models import Conversation, Participant
        self.start(self.ngozi, [self.tunde, self.halima])
        group = Conversation.objects.get(is_group=True)
        self.client.force_login(self.tunde)
        self.client.post(reverse('profiles:typing', args=[group.pk]))
        self.client.force_login(self.ngozi)
        updates = self.client.get(reverse('profiles:message_updates'), {'conversation': group.pk}).json()
        self.assertEqual(updates['thread']['typing'], ['Tunde'])
        Participant.objects.filter(user=self.tunde).update(typing_until=timezone.now() - timedelta(seconds=1))
        updates = self.client.get(reverse('profiles:message_updates'), {'conversation': group.pk}).json()
        self.assertEqual(updates['thread']['typing'], [])

    def test_the_header_badge_can_ask_for_just_the_count(self):
        self.start(self.ngozi, [self.tunde, self.halima])
        self.client.force_login(self.tunde)
        self.assertEqual(self.client.get(reverse('profiles:message_updates'), {'light': '1'}).json(), {'unread': 1})

    def test_the_people_picker_finds_members_but_not_blocked_ones(self):
        from .models import Block
        Block.objects.create(blocker=self.halima, blocked=self.ngozi)
        self.client.force_login(self.ngozi)
        names = [p['name'] for p in self.client.get(reverse('profiles:message_people'), {'q': 'a'}).json()['people']]
        self.assertEqual(names, [])  # fewer than two letters
        names = {p['name'] for p in self.client.get(reverse('profiles:message_people'), {'q': 'Sa'}).json()['people']}
        self.assertNotIn('Halima Sani', names)


class WhoReactedTests(NetworkTestCase):
    """Reactions are open to whoever may read the post, as on other networks."""

    def setUp(self):
        super().setUp()
        self.author = self.make_user('author@example.com', 'Ada', 'Eze')
        self.viewer = self.make_user('viewer@example.com', 'Vic', 'Musa')
        self.friend = self.make_user('friend@example.com', 'Fola', 'Ade')
        self.other = self.make_user('other@example.com', 'Obi', 'Uche')
        for user in (self.author, self.viewer, self.friend, self.other):
            self.published(user)
        Connection.objects.create(requester=self.friend, recipient=self.viewer, status=Connection.ACCEPTED)
        self.post = services.post_update(self.author, 'Reading aloud works', image=image_upload())
        services.react(self.friend, self.post, 'celebrate')
        services.react(self.other, self.post, 'like')
        self.url = reverse('profiles:reactions', args=[self.post.pk])
        self.client.force_login(self.viewer)

    def test_everyone_is_listed_with_connections_first(self):
        services.react(self.viewer, self.post, 'like')
        body = self.client.get(self.url).json()
        self.assertEqual([(p['name'], p['kind'], p['connection'], p['isMe']) for p in body['people']], [
            ('Vic Musa', 'like', '', True), ('Fola Ade', 'celebrate', 'connected', False), ('Obi Uche', 'like', '', False)])
        self.assertEqual((body['total'], body['counts']), (3, {'like': 2, 'celebrate': 1}))
        self.assertIsNone(body['people'][0]['connectUrl'])

    def test_one_reaction_at_a_time(self):
        body = self.client.get(self.url, {'kind': 'celebrate'}).json()
        self.assertEqual([p['name'] for p in body['people']], ['Fola Ade'])
        self.assertEqual((body['total'], body['unlisted']), (2, 0))

    def test_a_member_who_unpublished_is_counted_but_not_named(self):
        services.unpublish(Profile.objects.get(user=self.friend))
        response = self.client.get(self.url)
        self.assertNotContains(response, 'Fola')
        self.assertEqual((response.json()['total'], response.json()['unlisted']), (2, 1))
        self.assertEqual(self.client.get(reverse('profiles:thread', args=[self.post.pk])).json()['post']['reactions']['names'], [])

    def test_only_those_who_may_read_the_post_see_them(self):
        thread = reverse('profiles:thread', args=[self.post.pk])
        self.assertEqual(self.client.get(thread).status_code, 200)
        Profile.objects.filter(user=self.author).update(updates_visibility=PRIVATE)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.get(thread).status_code, 404)
        Profile.objects.filter(user=self.author).update(updates_visibility=PUBLIC)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 403)
        post = self.client.get(thread).json()['post']
        self.assertIsNone(post['reactionsUrl'])
        self.assertEqual(post['reactions']['names'], [])

    def test_the_card_names_connections_only(self):
        post = self.client.get(reverse('profiles:home')).inertia['props']['posts'][0]
        self.assertEqual(post['reactions']['names'], ['Fola Ade'])
        body = self.client.post(post['reactUrl'], {'kind': 'support'}, HTTP_ACCEPT='application/json').json()
        self.assertEqual((body['mine'], body['total'], body['names']), ('support', 3, ['Fola Ade']))

    def test_connecting_from_the_list(self):
        person = self.client.get(self.url, {'kind': 'like'}).json()['people'][0]
        first = self.client.post(person['connectUrl'], HTTP_ACCEPT='application/json')
        self.assertEqual(first.json(), {'connection': 'sent'})
        self.client.force_login(self.other)
        back = self.client.post(reverse('profiles:connect', args=[self.viewer.profile.username]), HTTP_ACCEPT='application/json')
        self.assertEqual(back.json(), {'connection': 'connected'})

    def test_the_thread_has_every_comment(self):
        for n in range(4):
            services.add_comment(self.friend, self.post, f'Comment {n}')
        card = self.client.get(reverse('profiles:home')).inertia['props']['posts'][0]
        self.assertEqual((len(card['comments']), card['commentTotal']), (2, 4))
        self.assertEqual(len(self.client.get(card['threadUrl']).json()['post']['comments']), 4)

    def test_long_lists_come_in_pages(self):
        from unittest import mock
        with mock.patch('profiles.views.REACTIONS_PER_PAGE', 1):
            first = self.client.get(self.url).json()
            second = self.client.get(self.url, {'page': first['nextPage']}).json()
        self.assertEqual([p['name'] for p in first['people'] + second['people']], ['Fola Ade', 'Obi Uche'])
        self.assertIsNone(second['nextPage'])


class CommentThreadTests(NetworkTestCase):
    """Replies under comments, and reactions to both."""

    def setUp(self):
        super().setUp()
        self.author = self.make_user('author@example.com', 'Ada', 'Eze')
        self.vic = self.make_user('vic@example.com', 'Vic', 'Musa')
        self.fola = self.make_user('fola@example.com', 'Fola', 'Ade')
        for user in (self.author, self.vic, self.fola):
            self.published(user)
        self.post = services.post_update(self.author, 'Reading aloud works')
        self.first = services.add_comment(self.vic, self.post, 'It does')
        self.reply = services.add_comment(self.fola, self.post, 'Since when?', self.first)
        Notification.objects.all().delete()

    def thread(self, user=None):
        if user:
            self.client.force_login(user)
        return self.client.get(reverse('profiles:thread', args=[self.post.pk])).json()['post']

    def say(self, **data):
        return self.client.post(reverse('profiles:comment', args=[self.post.pk]), data, HTTP_ACCEPT='application/json')

    def told(self):
        return {(n.user.first_name, n.kind, n.message) for n in Notification.objects.all()}

    def test_replies_come_under_their_comment(self):
        post = self.thread(self.vic)
        self.assertEqual((post['commentTotal'], post['threadTotal'], len(post['comments'])), (2, 1, 1))
        reply = post['comments'][0]['replies'][0]
        self.assertEqual((reply['text'], reply['parentId'], reply['replyTo']), ('Since when?', self.first.pk, None))

    def test_a_reply_to_a_reply_joins_the_thread_and_names_its_person(self):
        self.client.force_login(self.vic)
        body = self.say(text='Always', answering=self.reply.pk).json()
        self.assertEqual(body['total'], 3)
        self.assertEqual((body['comment']['parentId'], body['comment']['replyTo']['name']), (self.first.pk, 'Fola Ade'))
        self.assertEqual([r['text'] for r in self.thread()['comments'][0]['replies']], ['Since when?', 'Always'])

    def test_each_person_is_told_once(self):
        services.add_comment(self.vic, self.post, 'Always', self.reply)
        self.assertEqual(self.told(), {('Fola', 'reply', 'Vic Musa replied to your reply'),
                                       ('Ada', 'comment', 'Vic Musa replied to a comment on your post')})
        Notification.objects.all().delete()
        services.add_comment(self.author, self.post, 'Thanks', self.reply)
        self.assertEqual(self.told(), {('Fola', 'reply', 'Ada Eze replied to your reply'),
                                       ('Vic', 'reply', 'Ada Eze replied to your comment')})
        self.assertTrue(Notification.objects.first().url.startswith(self.post.get_absolute_url() + '#comment-'))

    def test_replies_need_a_comment_on_this_post_that_is_still_there(self):
        elsewhere = services.add_comment(self.vic, services.post_update(self.author, 'Another'), 'Hi')
        self.client.force_login(self.fola)
        for answering in (elsewhere.pk, 999999, 'x'):
            self.assertEqual(self.say(text='Hello', answering=answering).status_code, 400, answering)
        Comment.objects.filter(pk=self.first.pk).update(is_hidden=True)
        self.assertEqual(self.say(text='Hello', answering=self.first.pk).status_code, 400)
        self.assertEqual(self.say(text='Hello', answering=self.reply.pk).status_code, 400)

    def test_replies_go_when_their_comment_does(self):
        services.unpublish(Profile.objects.get(user=self.vic))
        post = self.thread(self.author)
        self.assertEqual((post['commentTotal'], post['comments']), (0, []))
        self.client.force_login(self.vic)
        self.client.post(reverse('profiles:delete_comment', args=[self.first.pk]))
        self.assertFalse(Comment.objects.exists())

    def test_reacting_to_a_comment(self):
        self.client.force_login(self.fola)
        url = self.thread()['comments'][0]['reactUrl']
        def react(kind):
            return self.client.post(url, {'kind': kind}, HTTP_ACCEPT='application/json').json()
        self.assertEqual(react('like'), {'total': 1, 'top': ['like'], 'mine': 'like'})
        self.assertEqual(react('insightful'), {'total': 1, 'top': ['insightful'], 'mine': 'insightful'})
        self.assertEqual(self.told(), {('Vic', 'comment_reaction', 'Fola Ade reacted to your comment')})
        self.assertEqual(self.thread()['comments'][0]['reactions']['mine'], 'insightful')
        self.assertIsNone(self.thread(self.author)['comments'][0]['reactions']['mine'])
        self.client.force_login(self.fola)
        self.assertEqual(react('insightful'), {'total': 0, 'top': [], 'mine': None})
        self.assertEqual(self.client.post(url, {'kind': 'angry'}, HTTP_ACCEPT='application/json').status_code, 400)
        self.assertEqual(self.post.reactions.count(), 0)

    def test_who_reacted_to_a_reply(self):
        services.react_to_comment(self.vic, self.reply, 'celebrate')
        services.react(self.author, self.post, 'like')
        url = self.thread(self.author)['comments'][0]['replies'][0]['reactionsUrl']
        body = self.client.get(url).json()
        self.assertEqual([(p['name'], p['kind']) for p in body['people']], [('Vic Musa', 'celebrate')])
        Comment.objects.filter(pk=self.reply.pk).update(is_hidden=True)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_a_private_post_takes_no_reactions_to_its_comments(self):
        Profile.objects.filter(user=self.author).update(updates_visibility=PRIVATE)
        with self.assertRaises(services.NetworkError):
            services.react_to_comment(self.fola, self.first, 'like')

    def test_more_comments_do_not_mean_more_queries(self):
        from django.db import connection as db
        from django.test.utils import CaptureQueriesContext
        self.client.force_login(self.vic)
        self.thread()
        with CaptureQueriesContext(db, ) as before:
            self.thread()
        for n in range(5):
            comment = services.add_comment(self.fola, self.post, f'Comment {n}')
            services.add_comment(self.author, self.post, 'Reply', services.add_comment(self.fola, self.post, 'Reply', comment))
            services.react_to_comment(self.author, comment, 'like')
        with CaptureQueriesContext(db) as after:
            self.assertEqual(self.thread()['commentTotal'], 17)
        self.assertEqual(len(after), len(before))
