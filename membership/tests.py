import re
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (
    ConferenceCertificate,
    EltanConference,
    EltanConferenceRegistration,
)

User = get_user_model()


class ConferenceCertificateTests(TestCase):
    """Certificates of Participation: who can get one, and when.

    The rules that matter here are the ones an attendee will notice going wrong:
    a certificate must not be downloadable before the committee releases it or
    before the money is confirmed, a non-member with no account must still be
    able to reach theirs, and nobody may fetch somebody else's.
    """

    @classmethod
    def setUpTestData(cls):
        cls.conference = EltanConference.objects.create(
            title='15th Annual National Conference',
            theme='Expanding Frontiers',
            description='Annual conference.',
            start_date=date(2026, 9, 1),
            end_date=date(2026, 9, 4),
            venue='Chrisland University, Abeokuta',
            registration_start=date(2026, 1, 1),
            registration_end=date(2026, 8, 25),
            member_fee=Decimal('30000'),
            member_early_bird_fee=Decimal('25000'),
            non_member_fee=Decimal('40000'),
            non_member_early_bird_fee=Decimal('35000'),
            international_delegate_fee=Decimal('100000'),
            certificates_released=True,
        )
        cls.member = User.objects.create_user(
            email='member@example.com', password='pw12345!',
            first_name='Ngozi', last_name='Okonkwo',
        )
        cls.member_registration = EltanConferenceRegistration.objects.create(
            conference=cls.conference, user=cls.member, registration_type='member',
            amount_paid=Decimal('30000'), payment_status='completed',
            ticket_id='ELTAN-2026-MEM001',
        )
        cls.guest_registration = EltanConferenceRegistration.objects.create(
            conference=cls.conference, registration_type='non_member',
            amount_paid=Decimal('40000'), payment_status='completed',
            ticket_id='ELTAN-2026-GST001',
            email='guest@example.com', first_name='Samuel', last_name='Adeyemi',
        )

    def member_certificate_url(self, registration=None):
        registration = registration or self.member_registration
        return reverse('conference_certificate', args=[registration.pk])

    # -- Member downloads ---------------------------------------------------

    def test_member_downloads_a_pdf(self):
        self.client.force_login(self.member)
        response = self.client.get(self.member_certificate_url())

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF'))
        self.assertIn('Ngozi_Okonkwo', response['Content-Disposition'])

    def test_certificate_is_issued_on_first_download_and_reused_after(self):
        self.client.force_login(self.member)
        self.assertEqual(ConferenceCertificate.objects.count(), 0)

        self.client.get(self.member_certificate_url())
        certificate = ConferenceCertificate.objects.get(registration=self.member_registration)
        self.assertTrue(certificate.certificate_id.startswith('ELTAN-CERT-2026-'))
        self.assertEqual(certificate.participant_name, 'Ngozi Okonkwo')
        self.assertEqual(certificate.download_count, 1)

        # A second download must not mint a new id — people quote the one they have.
        self.client.get(self.member_certificate_url())
        certificate.refresh_from_db()
        self.assertEqual(ConferenceCertificate.objects.count(), 1)
        self.assertEqual(certificate.download_count, 2)

    def test_name_is_snapshotted_at_issue_time(self):
        """A later profile edit must not change a certificate already in the wild."""
        self.client.force_login(self.member)
        self.client.get(self.member_certificate_url())

        self.member.first_name = 'Ngozichukwu'
        self.member.save()

        certificate = ConferenceCertificate.objects.get(registration=self.member_registration)
        self.assertEqual(certificate.participant_name, 'Ngozi Okonkwo')

    def test_no_download_before_certificates_are_released(self):
        self.conference.certificates_released = False
        self.conference.save()

        self.client.force_login(self.member)
        response = self.client.get(self.member_certificate_url())

        self.assertEqual(response.status_code, 302)
        self.assertEqual(ConferenceCertificate.objects.count(), 0)

    def test_no_download_before_payment_is_confirmed(self):
        self.member_registration.payment_status = 'pending'
        self.member_registration.save()

        self.client.force_login(self.member)
        response = self.client.get(self.member_certificate_url())

        self.assertEqual(response.status_code, 302)
        self.assertEqual(ConferenceCertificate.objects.count(), 0)

    def test_cannot_download_another_attendees_certificate(self):
        other = User.objects.create_user(
            email='other@example.com', password='pw12345!',
            first_name='Chidi', last_name='Nwosu',
        )
        self.client.force_login(other)
        response = self.client.get(self.member_certificate_url())

        self.assertEqual(response.status_code, 404)

    def test_anonymous_visitor_is_sent_to_login(self):
        response = self.client.get(self.member_certificate_url())
        self.assertEqual(response.status_code, 302)

    def test_revoked_certificate_cannot_be_downloaded(self):
        self.client.force_login(self.member)
        self.client.get(self.member_certificate_url())

        certificate = ConferenceCertificate.objects.get(registration=self.member_registration)
        certificate.is_revoked = True
        certificate.save()

        response = self.client.get(self.member_certificate_url())
        self.assertEqual(response.status_code, 302)

    # -- Non-member lookup --------------------------------------------------

    def test_the_ticket_id_alone_is_enough(self):
        """The whole point of the page: a non-member has no dashboard.

        Requiring an email address as well turned a two-second job into a
        support ticket for anyone who registered under a colleague's address or
        misremembered which one they used.
        """
        response = self.client.post(reverse('certificate_lookup'), {
            'ticket_id': 'ELTAN-2026-GST001',
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        certificate = ConferenceCertificate.objects.get(registration=self.guest_registration)
        self.assertEqual(certificate.participant_name, 'Samuel Adeyemi')

    def test_the_ticket_id_is_not_case_sensitive(self):
        """Nobody retypes a ticket id in the case it was printed in."""
        response = self.client.post(reverse('certificate_lookup'), {
            'ticket_id': 'eltan-2026-gst001',
        })
        self.assertEqual(response['Content-Type'], 'application/pdf')

    def test_a_ticket_id_still_works_when_the_email_does_not_match(self):
        """The id is the credential; a mistyped address must not block it."""
        response = self.client.post(reverse('certificate_lookup'), {
            'email': 'someone.else@example.com',
            'ticket_id': 'ELTAN-2026-GST001',
        })
        self.assertEqual(response['Content-Type'], 'application/pdf')

    def test_an_unknown_ticket_id_is_refused(self):
        response = self.client.post(reverse('certificate_lookup'), {
            'ticket_id': 'ELTAN-2026-NOPE99',
        })

        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(response.get('Content-Type'), 'application/pdf')
        self.assertContains(response, 'No registration found')
        self.assertEqual(ConferenceCertificate.objects.count(), 0)

    def test_an_empty_form_asks_for_one_or_the_other(self):
        response = self.client.post(reverse('certificate_lookup'), {})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Enter your ticket ID')

    def test_a_ticket_id_for_an_unconfirmed_payment_is_still_refused(self):
        """The id opens the page, not the certificate — the rules still apply."""
        unpaid = EltanConferenceRegistration.objects.create(
            conference=self.conference, registration_type='non_member',
            amount_paid=Decimal('40000'), payment_status='pending',
            ticket_id='ELTAN-2026-UNPAID', email='unpaid@example.com',
            first_name='Bola', last_name='Ade',
        )
        response = self.client.post(reverse('certificate_lookup'), {
            'ticket_id': unpaid.ticket_id,
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(ConferenceCertificate.objects.count(), 0)

    def test_email_only_lookup_sends_a_working_link(self):
        response = self.client.post(reverse('certificate_lookup'), {
            'email': 'guest@example.com', 'ticket_id': '',
        }, follow=True)

        self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]
        body = sent.body + ''.join(part for part, _ in getattr(sent, 'alternatives', []))
        match = re.search(r'/conference-certificate/download/([^/\s"\']+)/', body)
        self.assertIsNotNone(match, 'the email should contain a signed download link')

        download = self.client.get(
            reverse('conference_certificate_link', args=[match.group(1)])
        )
        self.assertEqual(download['Content-Type'], 'application/pdf')

    def test_unknown_email_gets_the_same_answer_and_no_mail(self):
        """The form must not reveal who did and did not attend."""
        known = self.client.post(reverse('certificate_lookup'), {
            'email': 'guest@example.com', 'ticket_id': '',
        }, follow=True)
        mail.outbox = []
        unknown = self.client.post(reverse('certificate_lookup'), {
            'email': 'nobody@example.com', 'ticket_id': '',
        }, follow=True)

        self.assertEqual(len(mail.outbox), 0)
        self.assertContains(known, 'we have just emailed')
        self.assertContains(unknown, 'we have just emailed')

    def test_tampered_download_token_is_refused(self):
        response = self.client.get(
            reverse('conference_certificate_link', args=['not-a-real-token'])
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(ConferenceCertificate.objects.count(), 0)

    # -- Verification -------------------------------------------------------

    def test_verification_confirms_a_genuine_certificate(self):
        certificate = self.member_registration.issue_certificate()
        response = self.client.get(
            reverse('verify_conference_certificate', args=[certificate.certificate_id])
        )

        result = response.inertia['props']['result']
        self.assertEqual(result['state'], 'valid')
        self.assertEqual(result['name'], 'Ngozi Okonkwo')

    def test_verification_reports_an_unknown_id(self):
        response = self.client.get(
            reverse('verify_conference_certificate', args=['ELTAN-CERT-2026-FAKE01'])
        )
        self.assertEqual(response.inertia['props']['result']['state'], 'missing')

    def test_verification_reports_a_revoked_certificate(self):
        certificate = self.member_registration.issue_certificate()
        certificate.is_revoked = True
        certificate.save()

        response = self.client.get(
            reverse('verify_conference_certificate', args=[certificate.certificate_id])
        )
        self.assertEqual(response.inertia['props']['result']['state'], 'revoked')

    # -- Rendering ----------------------------------------------------------

    def test_long_names_are_shrunk_rather_than_overflowing(self):
        from .conference_certificates import _fit_font_size, MIN_NAME_FONT_SIZE

        long_name = 'Dr. Oluwafunmilayo Adebisi-Oyelaran Ogundimu-Akintayo'
        max_width = 440
        size = _fit_font_size(long_name, 30, max_width)

        self.assertLess(size, 30)
        self.assertGreaterEqual(size, MIN_NAME_FONT_SIZE)

    def test_short_names_keep_the_full_size(self):
        from .conference_certificates import _fit_font_size

        self.assertEqual(_fit_font_size('Ada Eze', 30, 440), 30)

    def test_participant_name_falls_back_through_the_sources(self):
        walk_in = EltanConferenceRegistration.objects.create(
            conference=self.conference, registration_type='non_member',
            amount_paid=Decimal('40000'), payment_status='completed',
            email='initials.only@example.com',
        )
        self.assertEqual(walk_in.participant_name, 'initials.only')

    # -- Abuse throttling ---------------------------------------------------

    def test_repeated_misses_are_throttled_but_real_lookups_are_not(self):
        """Probing gets cut off; a genuine attendee is never locked out by it."""
        from django.core.cache import cache
        from .views import CERTIFICATE_LOOKUP_MAX_MISSES

        cache.clear()
        url = reverse('certificate_lookup')

        # A long run of successful downloads must not count against anyone.
        for _ in range(CERTIFICATE_LOOKUP_MAX_MISSES + 5):
            response = self.client.post(url, {
                'email': 'guest@example.com', 'ticket_id': 'ELTAN-2026-GST001',
            })
            self.assertEqual(response['Content-Type'], 'application/pdf')

        # Misses do count, and eventually stop being answered.
        for _ in range(CERTIFICATE_LOOKUP_MAX_MISSES):
            self.client.post(url, {'email': 'probe@example.com', 'ticket_id': 'ELTAN-2026-NOPE'})

        blocked = self.client.post(url, {'email': 'probe@example.com', 'ticket_id': 'ELTAN-2026-NOPE'})
        self.assertContains(blocked, 'Too many attempts')
        cache.clear()


class CertificateLookupMessagingTests(TestCase):
    """What the lookup page says when nothing can be emailed.

    Staying neutral about *this person* is right; staying neutral about whether
    the conference has released certificates at all is just confusing, and was
    the reason a staff member could ask for a link, be told one was sent, and
    watch nothing arrive.
    """

    @classmethod
    def setUpTestData(cls):
        cls.conference = EltanConference.objects.create(
            title='15th Annual National Conference', theme='T', description='d',
            start_date=date(2026, 9, 1), end_date=date(2026, 9, 4), venue='Abeokuta',
            registration_start=date(2026, 1, 1), registration_end=date(2026, 8, 25),
            member_fee=Decimal('30000'), member_early_bird_fee=Decimal('25000'),
            non_member_fee=Decimal('40000'), non_member_early_bird_fee=Decimal('35000'),
            international_delegate_fee=Decimal('100000'),
            certificates_released=False,
        )
        cls.registration = EltanConferenceRegistration.objects.create(
            conference=cls.conference, registration_type='non_member',
            amount_paid=Decimal('40000'), payment_status='completed',
            ticket_id='ELTAN-2026-GST001',
            email='guest@example.com', first_name='Samuel', last_name='Adeyemi',
        )

    def test_says_so_plainly_when_nothing_has_been_released(self):
        response = self.client.post(reverse('certificate_lookup'), {
            'email': 'guest@example.com', 'ticket_id': '',
        }, follow=True)

        self.assertContains(response, 'have not been released')
        self.assertNotContains(response, 'we have just emailed')
        self.assertEqual(len(mail.outbox), 0)

    def test_message_does_not_depend_on_the_address_being_real(self):
        """The unreleased notice is about the conference, so it cannot leak."""
        known = self.client.post(reverse('certificate_lookup'), {
            'email': 'guest@example.com', 'ticket_id': '',
        }, follow=True)
        unknown = self.client.post(reverse('certificate_lookup'), {
            'email': 'nobody@example.com', 'ticket_id': '',
        }, follow=True)

        self.assertContains(known, 'have not been released')
        self.assertContains(unknown, 'have not been released')

    def test_normal_neutral_message_returns_once_released(self):
        self.conference.certificates_released = True
        self.conference.save()

        response = self.client.post(reverse('certificate_lookup'), {
            'email': 'guest@example.com', 'ticket_id': '',
        }, follow=True)

        self.assertContains(response, 'we have just emailed')
        self.assertEqual(len(mail.outbox), 1)


class DashboardCertificateTests(TestCase):
    """The dashboard must never just go quiet about a certificate."""

    @classmethod
    def setUpTestData(cls):
        cls.conference = EltanConference.objects.create(
            title='15th Annual National Conference', theme='T', description='d',
            start_date=date(2026, 9, 1), end_date=date(2026, 9, 4), venue='Abeokuta',
            registration_start=date(2026, 1, 1), registration_end=date(2026, 8, 25),
            member_fee=Decimal('30000'), member_early_bird_fee=Decimal('25000'),
            non_member_fee=Decimal('40000'), non_member_early_bird_fee=Decimal('35000'),
            international_delegate_fee=Decimal('100000'),
            certificates_released=False,
        )
        cls.member = User.objects.create_user(
            email='member@example.com', password='pw12345!',
            first_name='Ngozi', last_name='Okonkwo')
        cls.registration = EltanConferenceRegistration.objects.create(
            conference=cls.conference, user=cls.member, registration_type='member',
            amount_paid=Decimal('30000'), payment_status='completed')

    def test_download_button_appears_once_released(self):
        self.conference.certificates_released = True
        self.conference.save()
        self.client.force_login(self.member)

        certificates = self.client.get(reverse('dash')).inertia['props']['conferenceCertificates']
        self.assertEqual([c['url'] for c in certificates['ready']],
                         [reverse('conference_certificate', args=[self.registration.pk])])

    def test_an_unreleased_certificate_is_explained_not_hidden(self):
        self.client.force_login(self.member)
        certificates = self.client.get(reverse('dash')).inertia['props']['conferenceCertificates']

        self.assertEqual([c['title'] for c in certificates['pending']], [self.conference.title])
        self.assertEqual(certificates['ready'], [])
        self.assertNotIn(reverse('conference_certificate', args=[self.registration.pk]),
                         str(self.client.get(reverse('dash')).inertia))

    def test_nothing_is_shown_when_the_member_never_attended(self):
        stranger = User.objects.create_user(
            email='stranger@example.com', password='pw12345!',
            first_name='Chidi', last_name='Nwosu')
        self.client.force_login(stranger)

        certificates = self.client.get(reverse('dash')).inertia['props']['conferenceCertificates']
        # Neither the "ready" nor the "not ready yet" notice has anything to show.
        self.assertEqual(certificates, {'ready': [], 'pending': []})

    def test_an_unpaid_registration_is_not_promised_a_certificate(self):
        self.registration.payment_status = 'pending'
        self.registration.save()
        self.client.force_login(self.member)

        certificates = self.client.get(reverse('dash')).inertia['props']['conferenceCertificates']
        self.assertEqual(certificates, {'ready': [], 'pending': []})


class RegistrationDetailPageTests(TestCase):
    """The detail page shares the public site's theme, not raw Bootstrap."""

    @classmethod
    def setUpTestData(cls):
        cls.conference = EltanConference.objects.create(
            title='15th Annual National Conference', theme='T', description='d',
            start_date=date(2026, 9, 1), end_date=date(2026, 9, 4), venue='Abeokuta',
            registration_start=date(2026, 1, 1), registration_end=date(2026, 8, 25),
            member_fee=Decimal('30000'), member_early_bird_fee=Decimal('25000'),
            non_member_fee=Decimal('40000'), non_member_early_bird_fee=Decimal('35000'),
            international_delegate_fee=Decimal('100000'),
            certificates_released=True)
        cls.member = User.objects.create_user(
            email='member@example.com', password='pw12345!',
            first_name='Ngozi', last_name='Okonkwo')
        cls.registration = EltanConferenceRegistration.objects.create(
            conference=cls.conference, user=cls.member, registration_type='member',
            amount_paid=Decimal('30000'), payment_status='completed',
            ticket_id='ELTAN-2026-MEM001')

    def test_it_uses_the_site_theme(self):
        self.client.force_login(self.member)
        response = self.client.get(
            reverse('conference_registration_detail', args=[self.registration.pk]))

        self.assertEqual(response.inertia['component'], 'Conferences/Registration')

    def test_it_shows_the_ticket_and_certificate(self):
        self.client.force_login(self.member)
        response = self.client.get(
            reverse('conference_registration_detail', args=[self.registration.pk]))

        registration = response.inertia['props']['registration']
        self.assertEqual(registration['ticket'], 'ELTAN-2026-MEM001')
        self.assertEqual(registration['certificate'], 'ready')
        self.assertEqual(registration['certificateUrl'], reverse('conference_certificate', args=[self.registration.pk]))


class ConferencePagesTests(TestCase):
    """The React conference pages, and the registration hand-off to payment."""

    @classmethod
    def setUpTestData(cls):
        cls.conference = EltanConference.objects.create(
            title='16th Annual National Conference', theme='Voices', description='<p>Annual.</p>',
            start_date=date(2099, 9, 1), end_date=date(2099, 9, 4), venue='Abeokuta',
            registration_start=date(2000, 1, 1), registration_end=date(2099, 8, 25),
            member_fee=Decimal('30000'), member_early_bird_fee=Decimal('25000'),
            non_member_fee=Decimal('40000'), non_member_early_bird_fee=Decimal('35000'),
            international_delegate_fee=Decimal('100'), virtual_attendee_fee=Decimal('10000'),
        )
        User = get_user_model()
        cls.visitor = User.objects.create_user(
            email='visitor@example.com', password='x', first_name='Ada', last_name='Obi', gender='Female')

    def details(self, **extra):
        return {'first_name': 'Ada', 'last_name': 'Obi', 'email': 'ada@example.com', 'phone': '0800', **extra}

    def test_the_conference_page_and_list_render(self):
        page = self.client.get(reverse('conference_detail', args=[self.conference.pk]))
        self.assertEqual(page.inertia['component'], 'Conferences/Detail')
        self.assertEqual(page.inertia['props']['fees']['member'], 30000.0)
        listing = self.client.get(reverse('conference_list'))
        self.assertEqual(listing.inertia['props']['active']['id'], self.conference.pk)

    def test_registering_hands_off_to_payment_with_a_full_page_load(self):
        response = self.client.post(
            reverse('conference_register', args=[self.conference.pk]), self.details(), HTTP_X_INERTIA='true')
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response['X-Inertia-Location'],
                         reverse('initiate_conference_registration', args=[self.conference.pk]))
        self.assertEqual(self.client.session['registration_data']['registration_type'], 'non_member')

    def test_only_a_subscribed_member_gets_the_member_rate(self):
        # The registration type travels in the form, so the server has to check it.
        self.client.force_login(self.visitor)
        self.client.post(reverse('conference_register', args=[self.conference.pk]),
                         self.details(registration_type='member'))
        self.assertEqual(self.client.session['registration_data']['registration_type'], 'non_member')

        self.visitor.is_subscribed = True
        self.visitor.save(update_fields=['is_subscribed'])
        self.client.post(reverse('conference_register', args=[self.conference.pk]), self.details())
        self.assertEqual(self.client.session['registration_data']['registration_type'], 'member')

    def test_virtual_and_international_choices_are_kept(self):
        url = reverse('conference_register', args=[self.conference.pk])
        page = self.client.get(url + '?type=virtual')
        self.assertEqual(page.inertia['props']['registrationType'], 'virtual')
        self.client.post(url, self.details(registration_type='non_member2'))
        self.assertEqual(self.client.session['registration_data']['registration_type'], 'non_member2')

    def test_the_sponsor_form_renders_with_the_chosen_level(self):
        page = self.client.get(reverse('sponsor_application', args=[self.conference.pk]) + '?level=gold')
        fields = {f['name']: f for f in page.inertia['props']['form']['fields']}
        self.assertEqual(fields['level']['value'], 'gold')


class CommunityPagesTests(TestCase):
    """SIGs, resources, newsletters and the staff payments screen as React pages."""

    @classmethod
    def setUpTestData(cls):
        from django.core.files.base import ContentFile
        from .models import Resource, Sigs
        User = get_user_model()
        cls.member = User.objects.create_user(email='m@example.com', password='x', first_name='Ada', last_name='Obi', gender='Female')
        cls.staff = User.objects.create_user(email='s@example.com', password='x', first_name='Sam', last_name='Eze', gender='Male', is_staff=True)
        cls.sig = Sigs.objects.create(title='Phonics', description='<p>Sounds first.</p>')
        cls.open_resource = Resource.objects.create(title='Lesson plans', file=ContentFile(b'zip', name='plans.zip'))
        cls.members_only = Resource.objects.create(title='Exam bank', is_public=False, file=ContentFile(b'zip', name='bank.zip'))

    def test_joining_a_sig_takes_a_post_and_a_membership(self):
        from .testing import make_current_member
        self.client.force_login(self.member)
        url = reverse('join_sig', args=[self.sig.pk])
        self.client.post(url)
        self.assertFalse(self.sig.is_member(self.member))
        make_current_member(self.member)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        self.assertTrue(self.sig.is_member(self.member))
        page = self.client.get(reverse('sig_detail', args=[self.sig.pk]))
        self.assertTrue(page.inertia['props']['sig']['joined'])
        self.assertEqual([m['name'] for m in page.inertia['props']['members']], ['Ada Obi'])
        self.client.post(reverse('leave_sig', args=[self.sig.pk]))
        self.assertFalse(self.sig.is_member(self.member))

    def test_sig_member_names_are_for_signed_in_visitors(self):
        from .models import SigsRegistration
        SigsRegistration.objects.create(user=self.member, sig=self.sig)
        page = self.client.get(reverse('sig_detail', args=[self.sig.pk]))
        self.assertEqual(page.inertia['props']['members'], [])
        self.assertEqual(page.inertia['props']['sig']['members'], 1)

    def test_only_staff_create_sigs(self):
        self.client.force_login(self.member)
        self.assertRedirects(self.client.get(reverse('add_sig')), reverse('sigs'))
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse('add_sig')).inertia['component'], 'Sigs/Create')

    def test_a_public_resource_downloads_and_is_counted(self):
        response = self.client.post(reverse('download-resource', args=[self.open_resource.pk]),
                                    {'name': 'Ada Obi', 'email': 'ada@example.com'})
        self.assertEqual(response.status_code, 200)
        self.assertIn('attachment', response['Content-Disposition'])
        self.open_resource.refresh_from_db()
        self.assertEqual(self.open_resource.download_count, 1)

    def test_a_members_only_resource_needs_a_current_membership(self):
        url = reverse('download-resource', args=[self.members_only.pk])
        details = {'name': 'Ada Obi', 'email': 'ada@example.com'}
        self.assertRedirects(self.client.post(url, details), reverse('resource'))
        listing = self.client.get(reverse('resource')).inertia['props']['resources']
        self.assertFalse({r['title']: r for r in listing}['Exam bank']['canDownload'])

        from .testing import make_current_member
        make_current_member(self.member)
        self.client.force_login(self.member)
        self.assertEqual(self.client.post(url, details).status_code, 200)

    def test_the_staff_payments_screen_is_staff_only(self):
        url = reverse('conference_verification')
        self.client.force_login(self.member)
        self.assertNotEqual(self.client.get(url).status_code, 200)
        self.client.force_login(self.staff)
        page = self.client.get(url)
        self.assertEqual(page.inertia['component'], 'Staff/ConferencePayments')
        self.assertIn('summary', page.inertia['props'])

    def test_the_staff_actions_only_return_to_this_site(self):
        self.client.force_login(self.staff)
        response = self.client.post(reverse('send_conference_tickets'), {'next': 'https://evil.example/'})
        self.assertRedirects(response, reverse('conference_verification'), fetch_redirect_response=False)


class LeftoverPagesTests(TestCase):
    def test_old_addresses_go_to_their_replacements(self):
        self.assertRedirects(self.client.get(reverse('home_classic')), reverse('home'), status_code=301, fetch_redirect_response=False)
        User = get_user_model()
        user = User.objects.create_user(email='c@example.com', password='x', first_name='C', last_name='D', gender='Male')
        self.client.force_login(user)
        self.assertRedirects(self.client.get(reverse('my_cpds')), reverse('portfolio:overview'), fetch_redirect_response=False)

    def test_a_membership_certificate_check(self):
        page = self.client.get(reverse('verify_certificate', args=[999999]))
        self.assertEqual(page.inertia['props']['result']['state'], 'missing')
        self.assertEqual(self.client.get(reverse('verifiedcert')).inertia['props']['result']['state'], 'legacy')


class PaymentResultTests(TestCase):
    def test_a_refreshed_success_page_shows_the_ticket(self):
        conference = EltanConference.objects.create(
            title='C', theme='T', description='d', start_date=date(2099, 1, 1), end_date=date(2099, 1, 2), venue='V',
            registration_start=date(2000, 1, 1), registration_end=date(2098, 12, 1),
            member_fee=Decimal('1'), member_early_bird_fee=Decimal('1'), non_member_fee=Decimal('1'), non_member_early_bird_fee=Decimal('1'))
        registration = EltanConferenceRegistration.objects.create(
            conference=conference, email='a@example.com', first_name='A', last_name='B', amount_paid=Decimal('1'),
            payment_status='completed', payment_reference='ref-1', ticket_id='ELTAN-2099-AAA111')
        EltanConferenceRegistration.objects.filter(pk=registration.pk).update(receipt_sent_at=timezone.now())
        page = self.client.get(reverse('payment_success') + '?reference=ref-1')
        self.assertEqual(page.inertia['component'], 'Conferences/PaymentResult')
        self.assertEqual(page.inertia['props']['registration']['ticket'], 'ELTAN-2099-AAA111')
        self.assertTrue(page.inertia['props']['registration']['paid'])
        self.assertIsNone(page.inertia['props']['registration']['detailUrl'])


class NewsSlugTests(TestCase):
    """Two news items may share a headline; a long headline still saves (the admin used to 500)."""

    def test_same_headline_twice_through_the_admin(self):
        from account.models import CustomUser
        from .models import News

        admin = CustomUser.objects.create_superuser(email='admin@example.com', password='pw-for-tests-only')
        self.client.force_login(admin)
        for _ in range(2):
            response = self.client.post(reverse('admin:membership_news_add'), {
                'headline': 'English Connects Workshop', 'author': 'ELTAN', 'short_desc': 'x', 'content': '<p>x</p>',
                'slug': '', 'category': 'event', 'is_published': 'on', 'views_count': '0', 'meta_description': '',
            })
            self.assertEqual(response.status_code, 302, response.content[:500])
        self.assertEqual(sorted(News.objects.values_list('slug', flat=True)),
                         ['english-connects-workshop', 'english-connects-workshop-2'])

    def test_a_long_headline_fits_the_slug(self):
        from .models import News
        item = News.objects.create(headline='A very long headline about the ELTAN annual conference ' * 3, author='ELTAN')
        self.assertLessEqual(len(item.slug), 50)
