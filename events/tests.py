import hashlib
import hmac
import io
import json
import shutil
import tempfile
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from account.models import CustomUser
from membership.models import Events, Subscription

from . import services
from .models import (
    MAX_CODE_ATTEMPTS,
    CertificateLog,
    CertificateTemplate,
    EventCertificate,
    EventQuestion,
    EventRegistration,
    EventResponse,
    EventSetup,
    EventSpeaker,
    EventType,
)

SECRET = 'sk_test_events'


def pdf_text(data):
    from pypdf import PdfReader
    return '\n'.join(page.extract_text() or '' for page in PdfReader(io.BytesIO(data)).pages)


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    PAYSTACK_SECRET_KEY=SECRET,
    SITE_URL='https://eltan.test',
)
class EventTestCase(TestCase):
    def setUp(self):
        media = tempfile.mkdtemp(prefix='eltan-events-tests-')
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)

        self.event = Events.objects.create(
            event_title='Teaching Reading in Multilingual Classrooms',
            event_date=timezone.localdate() + timedelta(days=7),
            event_location='Online (Zoom)', event_desc='<p>A webinar.</p>',
        )
        self.setup = EventSetup.objects.create(
            event=self.event, accepts_registrations=True,
            join_link='https://zoom.example/j/123', attendance_code='Fluency',
            cpd_hours=Decimal('2'),
        )
        mail.outbox = []

    def make_member(self, email='member@example.com'):
        user = CustomUser.objects.create_user(
            email=email, password='pw-for-tests-only', first_name='Ngozi', last_name='Okafor',
        )
        subscription = Subscription.objects.create(
            user=user, eltan_year='2026-2027', payment_status='paid',
            membership_type='New Membership', end_date=timezone.localdate() + timedelta(days=200),
        )
        Subscription.objects.filter(pk=subscription.pk).update(start_date=timezone.localdate() - timedelta(days=10))
        return user

    def register_guest(self, email='guest@example.com', **extra):
        return services.register(
            self.event, first_name='Ụzọ', last_name='Nwankwọ', email=email, **extra,
        )[0]

    def open_activity(self):
        self.setup.activity_is_open = True
        self.setup.save()

    def answers_post(self, code='fluency'):
        data = {'attendance_code': code}
        for question in self.event.questions.all():
            data[f'q{question.pk}'] = '4' if question.kind == EventQuestion.RATING else 'Pair reading.'
        return data


class SetupTests(EventTestCase):
    def test_new_setup_gets_default_activity_questions(self):
        self.assertEqual(self.event.questions.count(), 3)
        self.assertTrue(self.event.questions.filter(kind=EventQuestion.RATING).exists())

    def test_registration_closes_after_the_deadline(self):
        self.setup.registration_closes_at = timezone.now() - timedelta(hours=1)
        self.setup.save()
        with self.assertRaises(services.RegistrationError):
            self.register_guest()

    def test_registration_closes_when_full_without_a_waitlist(self):
        self.event.capacity = 1
        self.event.save()
        self.setup.waitlist_enabled = False
        self.setup.save()
        self.register_guest('one@example.com')
        with self.assertRaisesMessage(services.RegistrationError, 'fully booked'):
            self.register_guest('two@example.com')

    def test_an_event_not_registering_here_refuses(self):
        self.setup.accepts_registrations = False
        self.setup.save()
        with self.assertRaises(services.RegistrationError):
            self.register_guest()


class FreeRegistrationTests(EventTestCase):
    def test_a_guest_is_confirmed_at_once_and_sent_a_ticket(self):
        registration = self.register_guest()

        self.assertTrue(registration.is_confirmed)
        self.assertTrue(registration.ticket_id.startswith('EVT-'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(registration.ticket_id, mail.outbox[0].body)
        self.assertIn('https://zoom.example/j/123', mail.outbox[0].body)
        self.assertIn(registration.get_absolute_url(), mail.outbox[0].body)

    def test_registering_twice_returns_the_same_place(self):
        first = self.register_guest()
        second, created = services.register(
            self.event, first_name='Ụzọ', last_name='Nwankwọ', email='GUEST@example.com',
        )
        self.assertFalse(created)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(len(mail.outbox), 1)

    def test_the_register_view_sends_a_guest_to_their_page(self):
        response = self.client.post(reverse('events:register', args=[self.event.pk]), {
            'first_name': 'Bola', 'last_name': 'Ade', 'email': 'bola@example.com',
        })
        registration = EventRegistration.objects.get(email='bola@example.com')
        self.assertRedirects(response, registration.get_absolute_url())

        props = self.client.get(registration.get_absolute_url()).inertia['props']
        self.assertEqual(props['registration']['ticket'], registration.ticket_id)
        self.assertIn('zoom.example', props['joining']['link'])

    def test_a_forged_link_is_refused(self):
        registration = self.register_guest()
        response = self.client.get(reverse('events:registration', args=[f'{registration.pk}:forged']))
        self.assertEqual(response.status_code, 404)

    def test_the_detail_page_shows_the_form(self):
        props = self.client.get(reverse('events:detail', args=[self.event.pk])).inertia['props']
        self.assertTrue(props['signup']['here'])
        self.assertEqual(props['signup']['closedReason'], '')
        self.assertEqual(props['event']['cpdHours'], 2)

    def test_resend_link_answers_the_same_for_unknown_addresses(self):
        self.register_guest()
        mail.outbox = []
        for email in ('guest@example.com', 'nobody@example.com'):
            response = self.client.post(
                reverse('events:resend_link', args=[self.event.pk]), {'email': email}, follow=True,
            )
            self.assertContains(response, 'If that address is registered')
        self.assertEqual(len(mail.outbox), 1)


class PaidRegistrationTests(EventTestCase):
    def setUp(self):
        super().setUp()
        self.setup.member_fee = Decimal('2000')
        self.setup.guest_fee = Decimal('5000')
        self.setup.save()

    def paystack_initialise(self):
        response = MagicMock()
        response.json.return_value = {
            'status': True, 'data': {'authorization_url': 'https://checkout.paystack.test/abc'},
        }
        return patch('events.services.requests.post', return_value=response)

    def test_the_react_page_is_handed_to_paystack_with_a_full_page_load(self):
        with self.paystack_initialise():
            response = self.client.post(reverse('events:register', args=[self.event.pk]), {
                'first_name': 'Bola', 'last_name': 'Ade', 'email': 'bola@example.com',
            }, HTTP_X_INERTIA='true')
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response['X-Inertia-Location'], 'https://checkout.paystack.test/abc')

    def webhook(self, registration, amount=None):
        payload = json.dumps({
            'event': 'charge.success',
            'data': {
                'reference': registration.payment_reference, 'status': 'success',
                'amount': amount if amount is not None else int(registration.amount * 100),
                'metadata': {'kind': 'event_registration', 'event_registration_id': registration.pk},
            },
        }).encode()
        signature = hmac.new(SECRET.encode(), payload, hashlib.sha512).hexdigest()
        return self.client.post(
            reverse('paystack_webhook'), payload, content_type='application/json',
            HTTP_X_PAYSTACK_SIGNATURE=signature,
        )

    def test_a_guest_pays_the_guest_fee_through_paystack(self):
        with self.paystack_initialise() as post:
            response = self.client.post(reverse('events:register', args=[self.event.pk]), {
                'first_name': 'Bola', 'last_name': 'Ade', 'email': 'bola@example.com',
            })
        self.assertRedirects(response, 'https://checkout.paystack.test/abc', fetch_redirect_response=False)

        registration = EventRegistration.objects.get(email='bola@example.com')
        self.assertEqual(registration.status, EventRegistration.PENDING)
        self.assertEqual(registration.amount, Decimal('5000'))
        payload = post.call_args.kwargs['json']
        self.assertEqual(payload['amount'], 500000)
        self.assertEqual(payload['metadata']['kind'], 'event_registration')
        self.assertEqual(len(mail.outbox), 0)

    def test_a_member_pays_the_member_fee(self):
        member = self.make_member()
        self.client.force_login(member)
        with self.paystack_initialise():
            self.client.post(reverse('events:register', args=[self.event.pk]), {
                'first_name': 'Ngozi', 'last_name': 'Okafor', 'email': member.email,
            })
        registration = EventRegistration.objects.get(email=member.email)
        self.assertTrue(registration.is_member)
        self.assertEqual(registration.amount, Decimal('2000'))
        self.assertEqual(registration.user, member)

    def test_the_webhook_confirms_and_emails_once(self):
        with self.paystack_initialise():
            registration = self.register_guest()
        self.webhook(registration)
        self.webhook(registration)          # Paystack retries; so does the browser.

        registration.refresh_from_db()
        self.assertTrue(registration.is_confirmed)
        self.assertTrue(registration.ticket_id)
        self.assertEqual(len(mail.outbox), 1)

    def test_an_underpayment_is_not_confirmed(self):
        with self.paystack_initialise():
            registration = self.register_guest()
        self.webhook(registration, amount=100)
        registration.refresh_from_db()
        self.assertEqual(registration.status, EventRegistration.PENDING)

    def test_conference_payments_still_reach_the_conference_handler(self):
        self.assertFalse(services.is_event_payment({'reference': 'a1b2-uuid', 'metadata': {'conference_id': 3}}))

    def test_the_return_page_verifies_with_paystack(self):
        with self.paystack_initialise():
            registration = self.register_guest()
        verified = MagicMock()
        verified.json.return_value = {'data': {
            'reference': registration.payment_reference, 'status': 'success', 'amount': 500000,
        }}
        with patch('events.services.requests.get', return_value=verified):
            response = self.client.get(
                reverse('events:payment_return') + f'?reference={registration.payment_reference}',
            )
        self.assertRedirects(response, registration.get_absolute_url())
        registration.refresh_from_db()
        self.assertTrue(registration.is_confirmed)


class ActivityTests(EventTestCase):
    def setUp(self):
        super().setUp()
        self.registration = self.register_guest()
        mail.outbox = []

    def submit(self, code='fluency'):
        return self.client.post(
            reverse('events:submit_activity', args=[self.registration.token]), self.answers_post(code),
        )

    def test_the_activity_is_not_offered_until_it_opens(self):
        page = self.client.get(self.registration.get_absolute_url())
        self.assertNotContains(page, 'Attendance code')
        self.submit()
        self.assertFalse(EventCertificate.objects.exists())

    def test_the_right_code_and_answers_earn_a_certificate(self):
        self.open_activity()
        response = self.submit('  FLUENCY ')
        self.assertRedirects(response, self.registration.get_absolute_url())

        certificate = EventCertificate.objects.get(registration=self.registration)
        self.assertEqual(certificate.participant_name, 'Ụzọ Nwankwọ')
        self.assertEqual(certificate.cpd_hours, Decimal('2'))
        self.assertEqual(self.registration.response.answers.count(), 3)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(certificate.certificate_id, mail.outbox[0].body)

        certificate_props = self.client.get(self.registration.get_absolute_url()).inertia['props']['certificate']
        self.assertEqual(certificate_props['downloadUrl'], reverse('events:download_certificate', args=[self.registration.token]))
        self.assertIn('linkedin.com/profile/add', certificate_props['linkedinUrl'])

    def test_a_wrong_code_is_refused_and_counted(self):
        self.open_activity()
        response = self.submit('guess')
        self.assertContains(response, 'attendance code is not right')
        self.registration.refresh_from_db()
        self.assertEqual(self.registration.failed_code_attempts, 1)
        self.assertFalse(EventCertificate.objects.exists())

    def test_guessing_is_capped(self):
        self.open_activity()
        EventRegistration.objects.filter(pk=self.registration.pk).update(failed_code_attempts=MAX_CODE_ATTEMPTS)
        response = self.submit('fluency')
        self.assertContains(response, 'Too many incorrect')
        self.assertFalse(EventCertificate.objects.exists())

    def test_required_answers_are_required(self):
        self.open_activity()
        response = self.client.post(
            reverse('events:submit_activity', args=[self.registration.token]), {'attendance_code': 'fluency'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(EventCertificate.objects.exists())

    def test_the_activity_cannot_be_submitted_twice(self):
        self.open_activity()
        self.submit()
        self.submit()
        self.assertEqual(EventCertificate.objects.count(), 1)

    def test_an_unpaid_registration_cannot_do_the_activity(self):
        self.open_activity()
        EventRegistration.objects.filter(pk=self.registration.pk).update(status=EventRegistration.PENDING)
        self.submit()
        self.assertFalse(EventCertificate.objects.exists())


class CertificateTests(EventTestCase):
    def setUp(self):
        super().setUp()
        self.registration = self.register_guest()
        self.open_activity()
        self.client.post(
            reverse('events:submit_activity', args=[self.registration.token]), self.answers_post(),
        )
        self.certificate = EventCertificate.objects.get()

    def test_the_certificate_downloads_with_the_name_and_id(self):
        response = self.client.get(reverse('events:download_certificate', args=[self.registration.token]))
        self.assertEqual(response['Content-Type'], 'application/pdf')
        text = pdf_text(response.content)
        self.assertIn('Ụzọ Nwankwọ', text)
        self.assertIn(self.certificate.certificate_id, text)
        self.assertIn('2 CPD hours', text)
        self.certificate.refresh_from_db()
        self.assertEqual(self.certificate.download_count, 1)

    def test_uploaded_artwork_is_used_when_there_is_some(self):
        from reportlab.pdfgen import canvas
        buffer = io.BytesIO()
        sheet = canvas.Canvas(buffer, pagesize=(842, 595))
        sheet.drawString(100, 500, 'DESIGNED ARTWORK')
        sheet.save()
        self.setup.certificate_template = SimpleUploadedFile('art.pdf', buffer.getvalue())
        self.setup.save()

        response = self.client.get(reverse('events:download_certificate', args=[self.registration.token]))
        text = pdf_text(response.content)
        self.assertIn('DESIGNED ARTWORK', text)
        self.assertIn('Ụzọ Nwankwọ', text)

    def test_verification_confirms_a_genuine_certificate(self):
        result = self.client.get(reverse('events:verify_certificate', args=[self.certificate.certificate_id])).inertia['props']['result']
        self.assertEqual((result['state'], result['name']), ('valid', 'Ụzọ Nwankwọ'))

    def test_a_revoked_certificate_is_reported_and_not_served(self):
        EventCertificate.objects.filter(pk=self.certificate.pk).update(is_revoked=True)
        response = self.client.get(reverse('events:verify_certificate', args=[self.certificate.certificate_id]))
        self.assertEqual(response.inertia['props']['result']['state'], 'revoked')
        download = self.client.get(reverse('events:download_certificate', args=[self.registration.token]))
        self.assertEqual(download.status_code, 404)

    def test_an_unknown_id_is_not_found(self):
        response = self.client.get(reverse('events:verify_certificate', args=['ELTAN-EVT-2026-NOPE00']))
        self.assertEqual(response.inertia['props']['result'], {'state': 'missing', 'id': 'ELTAN-EVT-2026-NOPE00'})

    def test_the_linkedin_link_carries_the_certificate(self):
        from urllib.parse import parse_qs, urlparse
        from . import certificates

        url = certificates.linkedin_url(self.certificate, 'https://eltan.test/verify')
        query = parse_qs(urlparse(url).query)
        self.assertEqual(query['certId'], [self.certificate.certificate_id])
        self.assertEqual(query['certUrl'], ['https://eltan.test/verify'])
        self.assertIn('ELTAN', query['organizationName'][0])


class DashboardTests(EventTestCase):
    def test_a_member_sees_their_badge_and_open_activities(self):
        member = self.make_member()
        registration = services.register(self.event, user=member)[0]
        self.open_activity()
        self.client.force_login(member)

        page = self.client.get(reverse('dash'))
        self.assertEqual([a['title'] for a in page.inertia['props']['activitiesDue']], [self.event.event_title])

        services.complete_activity(
            EventRegistration.objects.get(pk=registration.pk), 'fluency',
            [(question, 'answer') for question in self.event.questions.all()],
        )
        props = self.client.get(reverse('dash')).inertia['props']
        self.assertEqual(props['activitiesDue'], [])
        self.assertEqual(len(props['badges']), 1)
        self.assertIn('linkedin.com/profile/add', props['badges'][0]['linkedinUrl'])
        self.assertEqual(props['stats']['certificates_earned'], 1)


class AdminTests(EventTestCase):
    def test_responses_export_as_csv(self):
        registration = self.register_guest()
        self.open_activity()
        services.complete_activity(
            EventRegistration.objects.get(pk=registration.pk), 'fluency',
            [(question, 'Pair reading.') for question in self.event.questions.all()],
        )
        staff = CustomUser.objects.create_superuser(email='admin@example.com', password='pw-for-tests-only')
        self.client.force_login(staff)
        response = self.client.post(reverse('admin:events_eventregistration_changelist'), {
            'action': 'export_responses', '_selected_action': [registration.pk],
        })
        self.assertEqual(response['Content-Type'], 'text/csv; charset=utf-8')
        self.assertIn('Pair reading.', response.content.decode())

    def test_the_events_admin_page_has_the_inlines(self):
        staff = CustomUser.objects.create_superuser(email='admin@example.com', password='pw-for-tests-only')
        self.client.force_login(staff)
        response = self.client.get(reverse('admin:membership_events_change', args=[self.event.pk]))
        self.assertContains(response, 'Post-event activity')
        self.assertContains(response, 'Activity questions')


# --- 2027 PRD, Feature 1 -------------------------------------------------------


class EventDetailsTests(EventTestCase):
    """EV-1, EV-2: type, mode, status and speakers."""

    def test_the_event_types_are_seeded(self):
        self.assertEqual(
            list(EventType.objects.values_list('name', flat=True)),
            ['Webinar', 'Workshop', 'Special Programme', 'Seminar', 'Training', 'Conference', 'Other'],
        )

    def test_status_follows_the_clock_and_the_switches(self):
        now = timezone.now()
        self.setup.starts_at = now + timedelta(hours=1)
        self.setup.ends_at = now + timedelta(hours=3)
        self.setup.save()
        self.assertEqual(self.setup.status(now), EventSetup.UPCOMING)
        self.assertEqual(self.setup.status(now + timedelta(hours=2)), EventSetup.ONGOING)
        self.assertEqual(self.setup.status(now + timedelta(hours=4)), EventSetup.COMPLETED)
        self.setup.is_cancelled = True
        self.assertEqual(self.setup.status(now), EventSetup.CANCELLED)
        self.event.is_published = False
        self.assertEqual(self.setup.status(now), EventSetup.DRAFT)

    def test_a_cancelled_event_takes_no_registrations(self):
        self.setup.is_cancelled = True
        self.setup.save()
        with self.assertRaisesMessage(services.RegistrationError, 'cancelled'):
            self.register_guest()

    def test_the_page_shows_type_mode_and_speakers(self):
        self.setup.event_type = EventType.objects.get(slug='webinar')
        self.setup.save()
        EventSpeaker.objects.create(event=self.event, name='Prof. Funmi Adeyemi', role='University of Lagos')
        page = self.client.get(reverse('events:detail', args=[self.event.pk]))
        props = page.inertia['props']
        self.assertEqual((props['event']['type'], props['event']['mode']), ('Webinar', 'Online'))
        self.assertEqual([sp['name'] for sp in props['speakers']], ['Prof. Funmi Adeyemi'])
        self.assertEqual(props['event']['statusLabel'], 'Upcoming')
        # An online event's link is for registrants only: not anywhere in the page.
        self.assertNotContains(page, 'zoom.example')


class ListingTests(EventTestCase):
    """EV-3: Upcoming and Past, filtered by type, mode and month."""

    def setUp(self):
        super().setUp()
        self.setup.event_type = EventType.objects.get(slug='webinar')
        self.setup.save()
        self.past = Events.objects.create(
            event_title='Assessment for Learning Training', event_date=timezone.localdate() - timedelta(days=30),
            event_location='Abuja', event_desc='<p>Training.</p>',
        )
        EventSetup.objects.create(
            event=self.past, event_type=EventType.objects.get(slug='training'), mode=EventSetup.IN_PERSON,
        )

    def titles(self, response, key):
        # The page's props, as the React page receives them.
        key = {'upcoming_events': 'upcoming', 'past_events': 'past'}[key]
        return [event['title'] for event in response.inertia['props'][key]]

    def test_upcoming_and_past_are_separate(self):
        response = self.client.get(reverse('events'))
        self.assertEqual(self.titles(response, 'upcoming_events'), [self.event.event_title])
        self.assertEqual(self.titles(response, 'past_events'), [self.past.event_title])

    def test_filter_by_type_and_mode(self):
        response = self.client.get(reverse('events'), {'type': 'training'})
        self.assertEqual(self.titles(response, 'upcoming_events'), [])
        self.assertEqual(self.titles(response, 'past_events'), [self.past.event_title])
        response = self.client.get(reverse('events'), {'mode': 'online'})
        self.assertEqual(self.titles(response, 'upcoming_events'), [self.event.event_title])
        self.assertEqual(self.titles(response, 'past_events'), [])

    def test_filter_by_month(self):
        month = self.past.event_date.strftime('%Y-%m')
        response = self.client.get(reverse('events'), {'month': month})
        self.assertEqual(self.titles(response, 'past_events'), [self.past.event_title])
        self.assertNotIn(self.event.event_title, self.titles(response, 'upcoming_events'))

    def test_a_multi_day_event_still_running_is_upcoming(self):
        self.past.event_end_date = timezone.localdate() + timedelta(days=1)
        self.past.save()
        response = self.client.get(reverse('events'))
        self.assertIn(self.past.event_title, self.titles(response, 'upcoming_events'))


class MembersOnlyTests(EventTestCase):
    def setUp(self):
        super().setUp()
        self.setup.members_only = True
        self.setup.save()

    def test_a_guest_is_refused(self):
        with self.assertRaisesMessage(services.RegistrationError, 'ELTAN members'):
            self.register_guest()

    def test_a_current_member_registers(self):
        member = self.make_member()
        registration = services.register(self.event, user=member)[0]
        self.assertTrue(registration.is_confirmed)

    def test_the_page_asks_guests_to_sign_in(self):
        signup = self.client.get(reverse('events:detail', args=[self.event.pk])).inertia['props']['signup']
        self.assertTrue(signup['membersOnlyBlocked'])


class WaitlistTests(EventTestCase):
    """EV-4: a full event takes a waitlist; a freed place goes to the first in line."""

    def setUp(self):
        super().setUp()
        self.event.capacity = 1
        self.event.save()
        self.first = self.register_guest('one@example.com')
        mail.outbox = []

    def test_a_full_event_waitlists_and_says_so(self):
        second = self.register_guest('two@example.com')
        self.assertEqual(second.status, EventRegistration.WAITLISTED)
        self.assertIsNone(second.ticket_id)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('waitlist', mail.outbox[0].subject)

    def test_registering_again_keeps_the_waitlist_place(self):
        second = self.register_guest('two@example.com')
        again = self.register_guest('two@example.com')
        self.assertEqual(again.pk, second.pk)
        self.assertEqual(again.waitlisted_at, second.waitlisted_at)

    def test_a_cancellation_confirms_the_first_in_line(self):
        second = self.register_guest('two@example.com')
        third = self.register_guest('three@example.com')
        mail.outbox = []
        services.cancel(self.first)
        second.refresh_from_db()
        third.refresh_from_db()
        self.assertTrue(second.is_confirmed)
        self.assertTrue(second.ticket_id)
        self.assertEqual(third.status, EventRegistration.WAITLISTED)
        self.assertEqual([m.to for m in mail.outbox], [['two@example.com']])

    def test_a_paid_place_is_offered_once_not_to_everyone(self):
        self.setup.guest_fee = Decimal('2000')
        self.setup.save()
        second = self.register_guest('two@example.com')
        third = self.register_guest('three@example.com')
        mail.outbox = []
        services.cancel(self.first)
        services.promote_waitlist(self.event)      # a second call must not offer the seat again
        second.refresh_from_db()
        third.refresh_from_db()
        self.assertEqual(second.status, EventRegistration.PENDING)
        self.assertEqual(third.status, EventRegistration.WAITLISTED)
        self.assertIn('place has opened', mail.outbox[0].subject)

    def test_a_waitlisted_registrant_cannot_pay(self):
        self.setup.guest_fee = Decimal('2000')
        self.setup.save()
        second = self.register_guest('two@example.com')
        with patch('events.services.start_payment') as start:
            response = self.client.post(reverse('events:pay', args=[second.token]))
        start.assert_not_called()
        self.assertRedirects(response, second.get_absolute_url())

    def test_an_attendee_leaves_the_waitlist_from_their_page(self):
        second = self.register_guest('two@example.com')
        props = self.client.get(second.get_absolute_url()).inertia['props']['registration']
        self.assertEqual(props['status'], EventRegistration.WAITLISTED)
        self.assertTrue(props['canCancel'])
        self.client.post(reverse('events:cancel_registration', args=[second.token]))
        second.refresh_from_db()
        self.assertEqual(second.status, EventRegistration.CANCELLED)

    def test_a_paid_confirmed_place_is_not_self_cancelled(self):
        EventRegistration.objects.filter(pk=self.first.pk).update(amount=Decimal('2000'))
        self.client.post(reverse('events:cancel_registration', args=[self.first.token]))
        self.first.refresh_from_db()
        self.assertTrue(self.first.is_confirmed)


class ReminderTests(EventTestCase):
    """EV-5: one reminder, inside the 24 hours before the start."""

    def setUp(self):
        super().setUp()
        self.registration = self.register_guest()
        mail.outbox = []

    def test_only_events_starting_within_a_day_are_due(self):
        self.setup.starts_at = timezone.now() + timedelta(hours=30)
        self.setup.save()
        self.assertEqual(services.due_reminders(), [])
        self.setup.starts_at = timezone.now() + timedelta(hours=20)
        self.setup.save()
        self.assertEqual([r.pk for r in services.due_reminders()], [self.registration.pk])

    def test_the_command_sends_each_reminder_once(self):
        from django.core.management import call_command

        self.setup.starts_at = timezone.now() + timedelta(hours=20)
        self.setup.save()
        call_command('send_event_reminders', stdout=io.StringIO())
        call_command('send_event_reminders', stdout=io.StringIO())
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('zoom.example/j/123', mail.outbox[0].body)

    def test_a_cancelled_event_sends_no_reminder(self):
        self.setup.starts_at = timezone.now() + timedelta(hours=20)
        self.setup.is_cancelled = True
        self.setup.save()
        self.assertEqual(services.due_reminders(), [])


class AttendanceTests(EventTestCase):
    """EV-6, EV-8: attendance first, then certificates, never the other way round."""

    def setUp(self):
        super().setUp()
        self.registration = self.register_guest()
        self.staff = CustomUser.objects.create_superuser(email='admin@example.com', password='pw-for-tests-only')
        mail.outbox = []

    def test_no_attendance_no_certificate(self):
        self.assertIsNone(services.issue_certificate(self.registration))
        self.assertFalse(EventCertificate.objects.exists())

    def test_staff_marking_then_bulk_issue_emails_the_pdf(self):
        services.mark_attended(self.registration, by=self.staff)
        issued, emailed = services.issue_certificates(self.event, by=self.staff)
        self.assertEqual((issued, emailed), (1, 1))
        certificate = EventCertificate.objects.get()
        self.assertEqual(certificate.log.get().action, CertificateLog.ISSUED)
        message = mail.outbox[0]
        name, content, mimetype = message.attachments[0]
        self.assertEqual(mimetype, 'application/pdf')
        self.assertIn(certificate.certificate_id, pdf_text(content))
        # A second run issues nothing new.
        self.assertEqual(services.issue_certificates(self.event), (0, 0))

    def test_a_pending_registration_cannot_be_marked(self):
        self.setup.guest_fee = Decimal('2000')
        self.setup.save()
        unpaid = self.register_guest('unpaid@example.com')
        self.assertFalse(services.mark_attended(unpaid))

    def test_completing_the_activity_is_self_check_in(self):
        self.open_activity()
        self.registration = EventRegistration.objects.get(pk=self.registration.pk)
        certificate = services.complete_activity(
            self.registration, 'fluency', [(q, 'answer') for q in self.event.questions.all()],
        )
        self.registration.refresh_from_db()
        self.assertEqual(self.registration.attendance_method, EventRegistration.SELF_CHECK_IN)
        self.assertIsNotNone(certificate)

    def test_door_check_in_by_ticket_id(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse('events:check_in', args=[self.event.pk]), {'ticket_id': self.registration.ticket_id.lower()},
        )
        self.assertContains(response, 'is checked in')
        self.registration.refresh_from_db()
        self.assertEqual(self.registration.attendance_method, EventRegistration.DOOR)
        self.assertEqual(self.registration.attendance_marked_by, self.staff)
        again = self.client.post(
            reverse('events:check_in', args=[self.event.pk]), {'ticket_id': self.registration.ticket_id},
        )
        self.assertContains(again, 'already checked in')

    def test_check_in_needs_permission(self):
        member = self.make_member('someone@example.com')
        self.client.force_login(member)
        response = self.client.get(reverse('events:check_in', args=[self.event.pk]))
        self.assertEqual(response.status_code, 403)

    def test_an_event_manager_can_check_in(self):
        from django.contrib.auth.models import Group

        manager = CustomUser.objects.create_user(
            email='manager@example.com', password='pw-for-tests-only', first_name='E', last_name='M', is_staff=True,
        )
        manager.groups.add(Group.objects.get(name='Event managers'))
        self.client.force_login(manager)
        response = self.client.get(reverse('events:check_in', args=[self.event.pk]))
        self.assertEqual(response.status_code, 200)

    def test_admin_bulk_mark_and_issue(self):
        other = self.register_guest('other@example.com')
        self.client.force_login(self.staff)
        changelist = reverse('admin:events_eventregistration_changelist')
        self.client.post(changelist, {'action': 'mark_attended', '_selected_action': [self.registration.pk]})
        self.client.post(changelist, {
            'action': 'issue_certificates', '_selected_action': [self.registration.pk, other.pk],
        })
        self.assertEqual(
            list(EventCertificate.objects.values_list('registration__email', flat=True)), ['guest@example.com'],
        )

    def test_registrants_export_as_csv(self):
        services.mark_attended(self.registration, by=self.staff)
        self.client.force_login(self.staff)
        response = self.client.post(reverse('admin:membership_events_changelist'), {
            'action': 'export_registrants', '_selected_action': [self.event.pk],
        })
        content = response.content.decode()
        self.assertIn('guest@example.com', content)
        self.assertIn('Marked by staff', content)


class CertificateDesignTests(EventTestCase):
    """EV-7, EV-9: per-type templates, and a QR code to the verification page."""

    def setUp(self):
        super().setUp()
        self.registration = self.register_guest()
        services.mark_attended(self.registration)
        self.certificate = services.issue_certificate(self.registration, email=False)

    def render_text(self):
        from . import certificates
        certificate = EventCertificate.objects.get(pk=self.certificate.pk)    # as a fresh request sees it
        return pdf_text(certificates.render(certificate, 'https://eltan.test/verify/x'))

    def test_the_event_types_template_is_used(self):
        template = CertificateTemplate.objects.create(name='Training', statement='successfully completed')
        webinar = EventType.objects.get(slug='webinar')
        webinar.certificate_template = template
        webinar.save()
        self.setup.event_type = webinar
        self.setup.save()
        self.assertIn('successfully completed', self.render_text())

    def test_an_events_own_choice_beats_its_type(self):
        webinar = EventType.objects.get(slug='webinar')
        webinar.certificate_template = CertificateTemplate.objects.create(name='A', statement='type wording')
        webinar.save()
        self.setup.event_type = webinar
        self.setup.certificate_design = CertificateTemplate.objects.create(name='B', statement='event wording')
        self.setup.save()
        self.assertIn('event wording', self.render_text())

    def test_the_certificate_carries_a_qr_code(self):
        from pypdf import PdfReader
        from . import certificates

        page = PdfReader(io.BytesIO(certificates.render(self.certificate, 'https://eltan.test/v'))).pages[0]
        self.assertTrue(page.images)
        self.assertIn('eltan.test/v', self.render_text())

    def test_verification_lookup_form(self):
        response = self.client.get(reverse('events:verify_lookup'), {'code': self.certificate.certificate_id})
        self.assertRedirects(response, self.certificate.get_verify_url())
        page = self.client.get(reverse('events:verify_lookup'))
        self.assertEqual(page.inertia['component'], 'Events/Verify')
        self.assertIsNone(page.inertia['props']['result'])


class RevokeReissueTests(EventTestCase):
    """EV-11: revoke and reissue from the admin, each with a reason logged."""

    def setUp(self):
        super().setUp()
        self.registration = self.register_guest()
        services.mark_attended(self.registration)
        self.certificate = services.issue_certificate(self.registration, email=False)
        self.staff = CustomUser.objects.create_superuser(email='admin@example.com', password='pw-for-tests-only')
        self.client.force_login(self.staff)
        self.url = reverse('admin:events_eventcertificate_change', args=[self.certificate.pk])
        mail.outbox = []

    def post(self, **data):
        form = {'is_revoked': '', 'reason': '', 'log-TOTAL_FORMS': '1', 'log-INITIAL_FORMS': '1',
                'log-MIN_NUM_FORMS': '0', 'log-MAX_NUM_FORMS': '1000',
                'log-0-id': str(self.certificate.log.get().pk), 'log-0-certificate': str(self.certificate.pk)}
        form.update(data)
        return self.client.post(self.url, form)

    def test_revoking_needs_a_reason(self):
        response = self.post(is_revoked='on')
        self.assertContains(response, 'Give a reason')
        self.certificate.refresh_from_db()
        self.assertFalse(self.certificate.is_revoked)

    def test_revoking_is_logged_and_verification_says_not_valid(self):
        self.post(is_revoked='on', reason='Attendance recorded in error')
        self.certificate.refresh_from_db()
        self.assertTrue(self.certificate.is_revoked)
        entry = self.certificate.log.first()
        self.assertEqual((entry.action, entry.reason, entry.by), (CertificateLog.REVOKED,
                         'Attendance recorded in error', self.staff))
        page = self.client.get(self.certificate.get_verify_url())
        self.assertEqual(page.inertia['props']['result']['state'], 'revoked')

    def test_reissuing_takes_the_corrected_name_and_keeps_the_id(self):
        EventRegistration.objects.filter(pk=self.registration.pk).update(first_name='Uzo')
        self.post(reissue='on', reason='Name corrected at the attendee\'s request')
        self.certificate.refresh_from_db()
        self.assertEqual(self.certificate.participant_name, 'Uzo Nwankwọ')
        self.assertEqual(self.certificate.log.first().action, CertificateLog.REISSUED)
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(mail.outbox[0].attachments)


class BadgeTests(EventTestCase):
    """A badge is the face of a certificate: drawn or uploaded, shown and shared."""

    def setUp(self):
        super().setUp()
        self.webinar = EventType.objects.get(slug='webinar')
        self.setup.event_type = self.webinar
        self.setup.save()
        self.member = self.make_member()
        self.registration = services.register(self.event, user=self.member)[0]
        services.mark_attended(self.registration)
        EventResponse.objects.create(registration=self.registration)
        self.certificate = services.issue_certificate(EventRegistration.objects.get(pk=self.registration.pk))

    def test_a_badge_is_drawn_in_its_types_colour_unless_it_has_artwork(self):
        from . import badges

        data = badges.badge(self.certificate)
        self.assertEqual((data['kind'], data['kindSlug'], data['label'], data['colour'], data['image']),
                         ('Webinar', 'webinar', 'Webinar', 'orange', None))

        self.setup.badge_label = 'Reading'
        self.setup.badge_image = SimpleUploadedFile('badge.png', b'\x89PNG fake', content_type='image/png')
        self.setup.save()
        data = badges.badge(EventCertificate.objects.get(pk=self.certificate.pk))
        self.assertEqual(data['label'], 'Reading')
        self.assertIn('event_badges/', data['image'])

    def test_the_badge_page_is_public_and_says_whose_it_is(self):
        props = self.client.get(reverse('events:badge', args=[self.certificate.certificate_id])).inertia['props']
        self.assertEqual(props['holder']['name'], 'Ngozi Okafor')
        self.assertFalse(props['isHolder'])
        self.assertIsNone(props['linkedinAddUrl'])
        self.assertIn('share-offsite', props['linkedinShareUrl'])

        self.client.force_login(self.member)
        props = self.client.get(reverse('events:badge', args=[self.certificate.certificate_id])).inertia['props']
        self.assertTrue(props['isHolder'])
        self.assertIn('linkedin.com/profile/add', props['linkedinAddUrl'])

    def test_a_revoked_certificate_takes_its_badge_with_it(self):
        services.revoke_certificate(self.certificate, 'Did not attend')
        response = self.client.get(reverse('events:badge', args=[self.certificate.certificate_id]))
        self.assertEqual(response.status_code, 404)
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(reverse('dash')).inertia['props']['badges'], [])

    def test_the_eprofile_shows_badges_to_whom_it_shows_certificates(self):
        from profiles.models import Profile

        profile = Profile.for_user(self.member)
        profile.is_published = True
        profile.certificates_visibility = 'public'
        profile.save()
        url = profile.get_absolute_url()
        self.assertEqual([b['id'] for b in self.client.get(url).inertia['props']['badges']],
                         [self.certificate.certificate_id])
        badge_props = self.client.get(reverse('events:badge', args=[self.certificate.certificate_id])).inertia['props']
        self.assertEqual(badge_props['holder']['profileUrl'], url)

        profile.certificates_visibility = 'private'
        profile.save()
        self.assertEqual(self.client.get(url).inertia['props']['badges'], [])
        badge_props = self.client.get(reverse('events:badge', args=[self.certificate.certificate_id])).inertia['props']
        self.assertIsNone(badge_props['holder']['profileUrl'])

    def test_the_dashboard_counts_the_years_webinars_month_by_month(self):
        today = timezone.localdate()
        # The setup's event is a week ahead: move it into the past, this year.
        Events.objects.filter(pk=self.event.pk).update(event_date=today.replace(day=1))
        self.client.force_login(self.member)
        props = self.client.get(reverse('dash')).inertia['props']
        progress = props['webinarProgress']
        self.assertEqual((progress['year'], progress['held'], progress['earned']), (today.year, 1, 1))
        self.assertEqual(progress['months'][today.month - 1]['state'], 'earned')
        self.assertEqual(props['badges'][0]['kindSlug'], 'webinar')

    def test_the_certificate_email_links_to_the_badge(self):
        self.assertTrue(any(self.certificate.get_badge_url() in m.body for m in mail.outbox))


class AwardTests(EventTestCase):
    """The Yearly Professional Certificate after nine webinar badges, and special awards."""

    def setUp(self):
        super().setUp()
        from .models import Award
        self.Award = Award
        self.webinar = EventType.objects.get(slug='webinar')
        self.member = self.make_member()
        self.year = timezone.localdate().year

    def attend_webinar(self, month, user=None, kind=None):
        event = Events.objects.create(event_title=f'Webinar {month}', event_date=date(self.year, month, 10),
                                      event_location='Online', event_desc='<p>x</p>', is_published=True)
        EventSetup.objects.create(event=event, event_type=kind or self.webinar, accepts_registrations=True,
                                  cpd_hours=Decimal('1.5'))
        user = user or self.member
        registration = EventRegistration.objects.create(
            event=event, user=user, first_name=user.first_name, last_name=user.last_name, email=user.email,
            status=EventRegistration.CONFIRMED)
        services.mark_attended(registration)
        EventResponse.objects.create(registration=registration)
        return services.issue_certificate(EventRegistration.objects.get(pk=registration.pk))

    def test_the_ninth_webinar_badge_earns_the_yearly_certificate(self):
        from .models import AwardCertificate
        for month in range(1, 9):
            self.attend_webinar(month)
        self.assertFalse(AwardCertificate.objects.exists())
        mail.outbox = []
        self.attend_webinar(9)
        certificate = AwardCertificate.objects.get()
        self.assertEqual((certificate.award.kind, certificate.award.year), ('professional', self.year))
        self.assertEqual((certificate.webinar_count, certificate.cpd_hours, certificate.user), (9, Decimal('13.5'), self.member))
        self.assertTrue(certificate.certificate_id.startswith('ELTAN-PRO-'))
        self.assertTrue(any('Yearly Professional Certificate' in m.subject for m in mail.outbox))
        # A tenth badge does not issue a second one.
        self.attend_webinar(10)
        self.assertEqual(AwardCertificate.objects.count(), 1)

    def test_other_events_and_revoked_badges_do_not_count(self):
        from .models import AwardCertificate
        seminar = EventType.objects.get(slug='seminar')
        for month in range(1, 9):
            self.attend_webinar(month)
        self.attend_webinar(9, kind=seminar)
        self.assertFalse(AwardCertificate.objects.exists())
        services.revoke_certificate(EventCertificate.objects.filter(registration__event__event_title='Webinar 1').get(), 'x')
        self.attend_webinar(10)
        self.assertFalse(AwardCertificate.objects.exists())

    def test_the_threshold_and_switch_are_the_admins_to_set(self):
        from .models import AwardCertificate
        self.Award.objects.create(kind='professional', year=self.year, title='Annual CPD Certificate', required_badges=2)
        self.attend_webinar(1)
        self.attend_webinar(2)
        self.assertEqual(AwardCertificate.objects.get().certificate_title, 'Annual CPD Certificate')

        AwardCertificate.objects.all().delete()
        self.Award.objects.filter(kind='professional').update(is_active=False)
        self.attend_webinar(3)
        self.assertFalse(AwardCertificate.objects.exists())

    def test_catching_up_issues_to_everyone_who_already_qualifies(self):
        from . import awards
        award = self.Award.objects.create(kind='professional', year=self.year, title='Yearly Professional Certificate',
                                          required_badges=50)
        for month in range(1, 4):
            self.attend_webinar(month)
        award.required_badges = 3
        award.save()
        self.assertEqual(awards.issue_professional_for_year(self.year), 1)
        self.assertEqual(awards.issue_professional_for_year(self.year), 0)

    def test_the_yearly_certificate_pdf_and_pages(self):
        from . import awards
        from .models import AwardCertificate
        self.Award.objects.create(kind='professional', year=self.year, title='Yearly Professional Certificate',
                                  required_badges=2)
        self.attend_webinar(1)
        self.attend_webinar(2)
        certificate = AwardCertificate.objects.get()

        pdf = self.client.get(certificate.get_download_url())
        text = pdf_text(pdf.content)
        self.assertIn('Yearly Professional Certificate', text)
        self.assertIn('Ngozi Okafor', text)
        self.assertIn(f'2 monthly webinars in {self.year}', text)
        self.assertIn(certificate.certificate_id, text)

        verify = self.client.get(certificate.get_verify_url()).inertia['props']['result']
        self.assertEqual((verify['state'], verify['kind'], verify['name']), ('valid', 'award', 'Ngozi Okafor'))
        page = self.client.get(certificate.get_badge_url()).inertia['props']
        self.assertEqual((page['badge']['colour'], page['award']['professional']), ('gold', True))
        self.assertIsNone(page['downloadUrl'])

        self.client.force_login(self.member)
        dash = self.client.get(reverse('dash')).inertia['props']
        self.assertEqual([a['id'] for a in dash['awards']], [certificate.certificate_id])
        self.assertTrue(dash['professional']['earned'])
        self.assertEqual(self.client.get(certificate.get_badge_url()).inertia['props']['downloadUrl'],
                         certificate.get_download_url())

        awards.revoke(certificate, 'Issued in error')
        self.assertEqual(self.client.get(certificate.get_verify_url()).inertia['props']['result']['state'], 'revoked')
        self.assertEqual(self.client.get(certificate.get_download_url()).status_code, 404)
        self.assertEqual(self.client.get(reverse('dash')).inertia['props']['awards'], [])

    def test_the_dashboard_shows_progress_towards_the_yearly_certificate(self):
        for month in range(1, 4):
            self.attend_webinar(month)
        self.client.force_login(self.member)
        progress = self.client.get(reverse('dash')).inertia['props']['professional']
        self.assertEqual((progress['count'], progress['required'], progress['earned']), (3, 9, False))

    def test_an_admin_gives_a_special_award_from_the_admin(self):
        from .models import AwardCertificate
        admin_user = CustomUser.objects.create_superuser(email='admin@example.com', password='pw-for-tests-only')
        self.client.force_login(admin_user)
        mail.outbox = []
        response = self.client.post(reverse('admin:events_award_add'), {
            'kind': 'special', 'title': 'Award for Outstanding Service', 'year': '', 'required_badges': '9',
            'is_active': 'on', 'statement': '', 'description': 'For service to ELTAN.', 'cpd_hours': '',
            'certificate_design': '', 'badge_label': 'Service',
            'certificates-TOTAL_FORMS': '2', 'certificates-INITIAL_FORMS': '0',
            'certificates-MIN_NUM_FORMS': '0', 'certificates-MAX_NUM_FORMS': '1000',
            'certificates-0-user': str(self.member.pk), 'certificates-0-recipient_name': '',
            'certificates-0-email': '', 'certificates-0-citation': 'for coordinating the Kano chapter',
            'certificates-1-user': '', 'certificates-1-recipient_name': 'Bisi Ade',
            'certificates-1-email': 'Bisi@Example.com', 'certificates-1-citation': '',
        })
        self.assertEqual(response.status_code, 302, getattr(response, 'context', None) and response.context.get('errors'))
        given = AwardCertificate.objects.order_by('pk')
        self.assertEqual([(c.recipient_name, c.email) for c in given],
                         [('Ngozi Okafor', 'member@example.com'), ('Bisi Ade', 'bisi@example.com')])
        self.assertTrue(all(c.certificate_id.startswith('ELTAN-AWD-') and c.emailed_at for c in given))
        self.assertEqual(len(mail.outbox), 2)
        text = pdf_text(self.client.get(given[0].get_download_url()).content)
        self.assertIn('Award for Outstanding Service', text)
        self.assertIn('for coordinating the Kano chapter', text)

    def test_awards_lead_the_eprofile_badges_and_join_the_portfolio(self):
        from profiles.models import Profile
        from portfolio.sources import entries_for
        from .models import AwardCertificate
        award = self.Award.objects.create(kind='special', title='Award for Outstanding Service', cpd_hours=Decimal('3'))
        AwardCertificate.objects.create(award=award, user=self.member)
        self.attend_webinar(1)
        profile = Profile.for_user(self.member)
        profile.is_published = True
        profile.save()
        badges = self.client.get(profile.get_absolute_url()).inertia['props']['badges']
        self.assertEqual([b['kindSlug'] for b in badges], ['award', 'webinar'])
        entries = [e for e in entries_for(self.member) if e.source == 'award']
        self.assertEqual((entries[0].title, entries[0].cpd_hours), ('Award for Outstanding Service', Decimal('3')))


class GuestAccessTests(EventTestCase):
    """Guests keep their attendance; badges, the yearly certificate and taking part are for members."""

    def setUp(self):
        super().setUp()
        self.webinar = EventType.objects.get(slug='webinar')
        self.year = timezone.localdate().year
        self.guest = CustomUser.objects.create_user(
            email='guest.teacher@example.com', password='pw-for-tests-only', first_name='Tolu', last_name='Ade')

    def attend(self, month, *, user=None, email='guest.teacher@example.com'):
        event = Events.objects.create(event_title=f'Webinar {month}', event_date=date(self.year, month, 10),
                                      event_location='Online', event_desc='<p>x</p>', is_published=True)
        EventSetup.objects.create(event=event, event_type=self.webinar, accepts_registrations=True)
        registration = EventRegistration.objects.create(
            event=event, user=user, first_name='Tolu', last_name='Ade', email=email,
            status=EventRegistration.CONFIRMED)
        services.mark_attended(registration)
        EventResponse.objects.create(registration=registration)
        return services.issue_certificate(EventRegistration.objects.get(pk=registration.pk))

    def subscribe(self, user):
        from membership.testing import make_current_member
        with self.captureOnCommitCallbacks(execute=True):
            make_current_member(user)
            # The payment confirmation saves the subscription as paid.
            from membership.models import Subscription
            Subscription.objects.filter(user=user).last().save()

    def test_nine_badges_as_a_guest_earn_the_yearly_certificate_on_joining(self):
        from .models import AwardCertificate
        for month in range(1, 10):
            self.attend(month, user=self.guest)
        self.assertFalse(AwardCertificate.objects.exists())

        self.client.force_login(self.guest)
        props = self.client.get(reverse('dash')).inertia['props']
        self.assertEqual((props['badges'], props['lockedBadges']), ([], 9))
        self.assertEqual((props['professional']['member'], props['professional']['count']), (False, 9))
        self.assertTrue(all(r['certificateUrl'] for r in props['registrations']))

        mail.outbox = []
        self.subscribe(self.guest)
        certificate = AwardCertificate.objects.get()
        self.assertEqual((certificate.user, certificate.webinar_count), (self.guest, 9))
        self.assertTrue(any('Yearly Professional Certificate' in m.subject for m in mail.outbox))
        self.assertEqual(len(self.client.get(reverse('dash')).inertia['props']['badges']), 9)

    def test_registrations_without_an_account_count_once_the_person_joins(self):
        from .models import AwardCertificate
        stranger = 'walk.in@example.com'
        for month in range(1, 10):
            self.attend(month, email=stranger)
        self.assertFalse(AwardCertificate.objects.exists())
        self.assertIn('become a member', mail.outbox[-1].alternatives[0][0])

        account = CustomUser.objects.create_user(email=stranger, password='pw-for-tests-only',
                                                 first_name='Walk', last_name='In')
        self.subscribe(account)
        self.assertEqual(AwardCertificate.objects.get().user, account)

    def test_a_guests_badge_is_not_on_show(self):
        certificate = self.attend(1, user=self.guest)
        url = reverse('events:badge', args=[certificate.certificate_id])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.guest)
        page = self.client.get(url)
        self.assertEqual((page.status_code, page.inertia['component']), (403, 'Member/MembersOnly'))
        verify = self.client.get(certificate.get_verify_url()).inertia['props']['result']
        self.assertEqual((verify['state'], verify['badge']), ('valid', None))

        self.subscribe(self.guest)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_guests_read_but_do_not_take_part(self):
        from profiles.models import Connection, Profile, Update
        from membership.testing import make_current_member

        author = make_current_member(CustomUser.objects.create_user(
            email='author@example.com', password='pw-for-tests-only', first_name='Ife', last_name='Ola'))
        profile = Profile.for_user(author)
        profile.is_published = True
        profile.save()
        update = Update.objects.create(author=author, text='Hello colleagues')
        self.client.force_login(self.guest)

        feed = self.client.get(reverse('profiles:feed')).inertia['props']
        self.assertEqual((feed['mayTakePart'], feed['canPost']), (False, False))
        self.assertEqual(self.client.post(reverse('profiles:feed'), {'text': 'Hi'}).status_code, 302)
        self.assertFalse(Update.objects.filter(author=self.guest).exists())

        react = self.client.post(reverse('profiles:react', args=[update.pk]), {'kind': 'like'},
                                 HTTP_ACCEPT='application/json')
        self.assertEqual((react.status_code, react.json()['membersOnly']), (403, True))
        self.client.post(reverse('profiles:connect', args=[profile.username]))
        self.assertFalse(Connection.objects.exists())

        portfolio = self.client.get(reverse('portfolio:overview'))
        self.assertEqual((portfolio.status_code, portfolio.inertia['component']), (403, 'Member/MembersOnly'))


class SurveyWindowTests(EventTestCase):
    """A webinar's survey opens when it ends and closes 48 hours later, for good."""

    def setUp(self):
        super().setUp()
        self.setup.event_type = EventType.objects.get(slug='webinar')
        self.setup.starts_at = timezone.now() + timedelta(days=7)
        self.setup.ends_at = self.setup.starts_at + timedelta(hours=1)
        self.setup.save()
        self.registration = self.register_guest()
        mail.outbox = []

    def ended(self, **ago):
        self.setup.ends_at = timezone.now() - timedelta(**ago)
        self.setup.starts_at = self.setup.ends_at - timedelta(hours=1)
        self.setup.save()
        Events.objects.filter(pk=self.event.pk).update(event_date=self.setup.starts_at.date())

    def submit(self, code='fluency'):
        return self.client.post(
            reverse('events:submit_activity', args=[self.registration.token]), self.answers_post(code), follow=True)

    def state(self):
        return self.client.get(self.registration.get_absolute_url()).inertia['props']['activity']['state']

    def test_it_is_closed_before_the_end_whatever_the_switch_says(self):
        self.open_activity()
        self.assertEqual(self.state(), 'later')
        self.submit()
        self.assertFalse(EventResponse.objects.exists())

    def test_it_opens_by_itself_and_earns_the_certificate(self):
        self.ended(hours=47)
        self.assertEqual(self.state(), 'open')
        self.submit()
        self.assertTrue(EventCertificate.objects.filter(registration=self.registration).exists())

    def test_after_48_hours_it_is_forfeited(self):
        self.ended(hours=48, minutes=1)
        self.open_activity()
        self.assertEqual(self.state(), 'missed')
        self.assertContains(self.submit(), 'can no longer be earned')
        self.assertFalse(EventResponse.objects.exists())
        self.assertFalse(EventCertificate.objects.exists())

    def test_staff_cannot_issue_round_the_survey(self):
        self.ended(hours=72)
        services.mark_attended(self.registration)
        self.assertEqual(services.issue_certificates(self.event), (0, 0))

    def test_a_cancelled_webinar_has_no_survey(self):
        self.ended(hours=1)
        self.setup.is_cancelled = True
        self.setup.save()
        self.assertFalse(self.setup.activity_available)

    def run_command(self):
        from django.core.management import call_command
        call_command('send_event_reminders', stdout=io.StringIO())

    def test_registrants_are_invited_once_with_the_deadline(self):
        self.run_command()
        self.assertEqual(mail.outbox, [])
        self.ended(hours=1)
        self.run_command()
        self.run_command()
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('post-webinar survey', mail.outbox[0].body)
        self.assertIn('can no longer be earned', mail.outbox[0].body)
        self.assertIn('(Nigerian time)', mail.outbox[0].body)

    def test_nobody_is_invited_once_it_has_closed_or_they_have_done_it(self):
        self.ended(hours=49)
        self.assertEqual(services.due_survey_invitations(), [])
        self.ended(hours=1)
        self.submit()
        self.assertEqual(services.due_survey_invitations(), [])

    def test_a_webinar_with_no_end_time_counts_from_the_end_of_its_day(self):
        self.setup.starts_at = self.setup.ends_at = None
        self.setup.save()
        Events.objects.filter(pk=self.event.pk).update(event_date=timezone.localdate() - timedelta(days=1))
        self.assertEqual([r.pk for r in services.due_survey_invitations()], [self.registration.pk])

    def test_the_dashboard_gives_the_deadline(self):
        member = self.make_member()
        services.register(self.event, user=member)
        self.ended(hours=1)
        self.client.force_login(member)
        due = self.client.get(reverse('dash')).inertia['props']['activitiesDue']
        self.assertEqual(due[0]['name'], 'Post-webinar survey')
        self.assertIsNotNone(due[0]['closesAt'])


class WorkshopTests(EventTestCase):
    """Workshops and special programmes are earned by recorded attendance, not a form."""

    def setUp(self):
        super().setUp()
        self.setup.event_type = EventType.objects.get(slug='workshop')
        self.setup.save()
        self.registration = self.register_guest()

    def test_feedback_does_not_stand_in_for_attendance(self):
        self.open_activity()
        self.client.post(reverse('events:submit_activity', args=[self.registration.token]), self.answers_post())
        self.registration.refresh_from_db()
        self.assertTrue(EventResponse.objects.exists())
        self.assertFalse(self.registration.attended)
        self.assertFalse(EventCertificate.objects.exists())

    def test_recorded_attendance_earns_it_without_a_form(self):
        from . import badges

        services.mark_attended(self.registration)
        self.assertEqual(services.issue_certificates(self.event)[0], 1)
        badge = badges.badge(EventCertificate.objects.get())
        self.assertEqual((badge['colour'], badge['icon']), ('emerald', 'tools'))


class CategoryAdminTests(EventTestCase):
    """Creating an event starts with its category."""

    def setUp(self):
        super().setUp()
        self.add = reverse('admin:membership_events_add')
        self.client.force_login(
            CustomUser.objects.create_superuser(email='admin@example.com', password='pw-for-tests-only'))

    def initial(self, slug):
        response = self.client.get(self.add, {'category': slug})
        for formset in response.context['inline_admin_formsets']:
            if formset.opts.model is EventSetup:
                return response, formset.formset
        self.fail('No setup form')

    def post(self, slug, **changes):
        _, formset = self.initial(slug)
        form = formset.forms[0]
        prefix = formset.prefix
        data = {
            'event_title': 'New event', 'event_date': '2027-03-10', 'event_location': 'Online',
            'event_desc': '<p>About it</p>', 'is_published': 'on',
            'speakers-TOTAL_FORMS': 0, 'speakers-INITIAL_FORMS': 0,
            'questions-TOTAL_FORMS': 0, 'questions-INITIAL_FORMS': 0,
            f'{prefix}-TOTAL_FORMS': 1, f'{prefix}-INITIAL_FORMS': 0,
            f'{prefix}-MIN_NUM_FORMS': 1, f'{prefix}-MAX_NUM_FORMS': 1,
        }
        for name in form.fields:
            value = form.get_initial_for_field(form.fields[name], name)
            if value is not None and value is not False and value != '':
                data[f'{prefix}-0-{name}'] = 'on' if value is True else value
        for name, value in changes.items():
            data[f'{prefix}-0-{name}'] = value
        return self.client.post(f'{self.add}?category={slug}', data)

    def test_the_first_step_is_choosing_a_category(self):
        EventType.objects.filter(slug='other').update(is_active=False)
        response = self.client.get(self.add)
        self.assertTemplateUsed(response, 'events/admin/choose_category.html')
        for name in ('Webinar', 'Workshop', 'Special Programme'):
            self.assertContains(response, f'<h2>{name}</h2>')
        self.assertNotContains(response, '<h2>Other</h2>')

    def test_the_form_is_set_up_for_the_category(self):
        response, formset = self.initial('webinar')
        initial = formset.forms[0].initial
        self.assertEqual(initial['mode'], 'online')
        self.assertEqual(len(initial['attendance_code']), 6)
        self.assertContains(response, 'Post-webinar survey')
        self.assertNotIn('activity_is_open', formset.forms[0].fields)

        response, formset = self.initial('special-programme')
        self.assertEqual(formset.forms[0].initial['certificate_title'], 'Certificate of Completion')
        self.assertContains(response, 'Feedback form (optional)')

    def test_a_workshop_saves_with_nothing_but_its_presets(self):
        response = self.post('workshop')
        self.assertEqual(response.status_code, 302)
        setup = EventSetup.objects.get(event__event_title='New event')
        self.assertEqual((setup.event_type.slug, setup.mode), ('workshop', 'in_person'))

    def test_a_webinar_needs_an_end_time_and_a_code(self):
        response = self.post('webinar')
        self.assertContains(response, 'Give the end time')
        when = {'starts_at_0': '2027-03-10', 'starts_at_1': '15:00', 'ends_at_0': '2027-03-10', 'ends_at_1': '16:30'}
        self.assertContains(self.post('webinar', attendance_code='', **when), 'Set a code')
        self.assertContains(self.post('webinar', **{**when, 'ends_at_1': '14:00'}), 'must end after it starts')
        self.assertEqual(self.post('webinar', **when).status_code, 302)
        setup = EventSetup.objects.get(event__event_title='New event')
        self.assertEqual(setup.activity_deadline - setup.ends_at, timedelta(hours=48))

    def test_a_category_is_required(self):
        self.assertContains(self.post('workshop', event_type=''), 'This field is required')

    def test_the_webinar_category_cannot_be_deleted_or_reslugged(self):
        webinar = EventType.objects.get(slug='webinar')
        response = self.client.get(reverse('admin:events_eventtype_delete', args=[webinar.pk]))
        self.assertEqual(response.status_code, 403)
        page = self.client.get(reverse('admin:events_eventtype_change', args=[webinar.pk]))
        self.assertNotIn('slug', page.context['adminform'].form.fields)
        self.assertEqual(self.client.get(reverse('admin:events_eventtype_add')).status_code, 200)
        self.assertEqual(self.client.get(reverse('admin:events_eventtype_changelist')).status_code, 200)

    def test_the_events_page_carries_each_category(self):
        self.setup.event_type = EventType.objects.get(slug='workshop')
        self.setup.save()
        props = self.client.get(reverse('events')).inertia['props']
        self.assertEqual(props['upcoming'][0]['category']['icon'], 'tools')
        self.assertIn('special-programme', [t['slug'] for t in props['filters']['types']])
