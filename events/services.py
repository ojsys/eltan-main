"""What happens to a registration, kept apart from the views that trigger it.

Paystack reports a payment in two places — the attendee's browser coming back,
and the webhook the conference module already receives — so confirming has to
be callable from either, and safe when both arrive at once.
"""

import logging

import requests
from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F, Max, Q
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from membership.email_utils import build_html_email, send_now
from membership.models import Subscription

from .models import (
    MAX_CODE_ATTEMPTS,
    CertificateLog,
    EventAnswer,
    EventCertificate,
    EventRegistration,
    EventResponse,
    EventType,
)

MEMBERS_ONLY_MESSAGE = (
    'This event is for ELTAN members with a current subscription. '
    'Sign in with your member account, or renew your membership, to register.'
)

logger = logging.getLogger(__name__)

PAYSTACK_INITIALIZE_URL = 'https://api.paystack.co/transaction/initialize'
PAYSTACK_VERIFY_URL = 'https://api.paystack.co/transaction/verify/{reference}'
METADATA_KIND = 'event_registration'


class RegistrationError(Exception):
    """A registration could not go ahead, for a reason worth telling the person."""


def is_current_member(user):
    """A paid subscription covering today (membership.access)."""
    from membership.access import is_current_member as current
    return current(user)


def site_url(path):
    return f"{settings.SITE_URL}{path}"


# --- registering -------------------------------------------------------------

def register(event, *, user=None, first_name='', last_name='', email='', phone=''):
    """Create or resume a registration. Returns (registration, created).

    One place per email address per event. Registering again with an address
    already confirmed or waitlisted returns that registration rather than a
    second one; an unpaid one is picked up again, at today's price, so an
    abandoned payment can simply be retried.

    When the event is full and keeps a waitlist, the registration goes onto
    the waitlist instead — unpaid, since there is no place yet to pay for.
    """
    setup = event.setup
    reason = setup.registration_closed_reason()
    if reason:
        raise RegistrationError(reason)

    if user and user.is_authenticated:
        first_name = first_name or user.first_name
        last_name = last_name or user.last_name
        email = email or user.email
    email = (email or '').strip().lower()
    if not email or not first_name:
        raise RegistrationError('Please give your name and email address.')

    is_member = is_current_member(user)
    if setup.members_only and not is_member:
        raise RegistrationError(MEMBERS_ONLY_MESSAGE)

    existing = EventRegistration.objects.filter(event=event, email=email).first()
    if existing and existing.status in (EventRegistration.CONFIRMED, EventRegistration.WAITLISTED):
        return existing, False

    # Someone holding a place offered from the waitlist keeps it if they come
    # back through the form instead of the pay button.
    holding_offer = bool(existing and existing.status == EventRegistration.PENDING and existing.waitlisted_at)
    waitlist = setup.is_waitlisting and not holding_offer
    values = {
        'user': user if user and user.is_authenticated else None,
        'first_name': first_name.strip(), 'last_name': last_name.strip(),
        'phone': phone.strip(), 'is_member': is_member,
        'amount': setup.fee_for(is_member),
        'status': EventRegistration.WAITLISTED if waitlist else EventRegistration.PENDING,
        'waitlisted_at': timezone.now() if waitlist else (existing.waitlisted_at if holding_offer else None),
    }
    if existing:
        for field, value in values.items():
            setattr(existing, field, value)
        existing.save()
        registration, created = existing, False
    else:
        try:
            with transaction.atomic():
                registration = EventRegistration.objects.create(event=event, email=email, **values)
        except IntegrityError:
            # A double click got there first.
            return EventRegistration.objects.get(event=event, email=email), False
        created = True

    if waitlist:
        send_waitlisted(registration)
    elif not registration.amount:
        if registration.confirm():
            send_confirmation(registration)
    return registration, created


def cancel(registration):
    """Give up a place or a waitlist spot, and offer any freed place onward."""
    was_confirmed = registration.is_confirmed
    EventRegistration.objects.filter(pk=registration.pk).update(status=EventRegistration.CANCELLED)
    registration.refresh_from_db()
    if was_confirmed:
        promote_waitlist(registration.event)
    return registration


def promote_waitlist(event):
    """Offer open places to the waitlist, first come first served. Returns how many were offered.

    A free place is confirmed outright. A paid one becomes an unpaid
    registration and the person is emailed to pay; it is offered only as many
    times as there are places, so the waitlist is not emptied onto a few seats.
    """
    setup = getattr(event, 'setup', None)
    if setup is None or setup.is_cancelled or timezone.now() > setup.end:
        return 0
    open_places = setup.open_places
    queue = event.registrations.filter(status=EventRegistration.WAITLISTED).order_by('waitlisted_at', 'pk')
    if open_places is not None:
        # Unpaid offers already out are counted against the places, so a second
        # call does not offer the same seat to someone else.
        open_places -= event.registrations.filter(
            status=EventRegistration.PENDING, waitlisted_at__isnull=False,
        ).count()
        if open_places <= 0:
            return 0
        queue = queue[:open_places]

    offered = 0
    for registration in queue:
        updated = EventRegistration.objects.filter(
            pk=registration.pk, status=EventRegistration.WAITLISTED,
        ).update(status=EventRegistration.PENDING)
        if not updated:
            continue
        registration.refresh_from_db()
        offered += 1
        if not registration.amount:
            if registration.confirm():
                send_confirmation(registration)
        else:
            send_place_offered(registration)
    return offered


def start_payment(registration):
    """Open a Paystack checkout for the registration. Returns the URL to send them to."""
    payload = {
        'email': registration.email,
        'amount': int(registration.amount * 100),
        'currency': 'NGN',
        'reference': registration.payment_reference,
        'callback_url': site_url(reverse('events:payment_return')),
        'metadata': {
            'kind': METADATA_KIND,
            'event_registration_id': registration.pk,
            'event_id': registration.event_id,
            'full_name': registration.full_name,
        },
    }
    try:
        response = requests.post(
            PAYSTACK_INITIALIZE_URL, json=payload, timeout=20,
            headers={'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}'},
        )
        response.raise_for_status()
        body = response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.error('Paystack initialise failed for event registration %s: %s', registration.pk, exc)
        raise RegistrationError(
            'We could not reach the payment service. Your place is held — please try again in a moment.'
        ) from exc
    if not body.get('status') or not body.get('data', {}).get('authorization_url'):
        logger.error('Paystack refused event registration %s: %s', registration.pk, body)
        raise RegistrationError('The payment could not be started. Please try again.')
    return body['data']['authorization_url']


def is_event_payment(data):
    """Whether a Paystack charge belongs to an event registration."""
    metadata = data.get('metadata') or {}
    if isinstance(metadata, dict) and metadata.get('kind') == METADATA_KIND:
        return True
    return str(data.get('reference', '')).startswith('EVT-')


def apply_paystack_charge(data):
    """Confirm the registration a successful Paystack charge paid for.

    Used by the webhook with the event's own payload, and by the return page
    with the verify call's. Returns the registration, or None if it was not
    ours or could not be matched.
    """
    reference = data.get('reference', '')
    registration = EventRegistration.objects.filter(payment_reference=reference).first()
    if registration is None:
        logger.error('Event payment %s matches no registration', reference)
        return None
    if data.get('status', 'success') != 'success':
        return registration
    # Overpayment is fine — Paystack's fee is often added on top.
    if int(data.get('amount') or 0) < int(registration.amount * 100):
        logger.error(
            'Event registration %s underpaid: received %s, expected %s',
            registration.pk, data.get('amount'), int(registration.amount * 100),
        )
        return registration
    if registration.confirm(paystack_reference=reference):
        send_confirmation(registration)
    return registration


def verify_and_apply(reference):
    """Ask Paystack about a reference the browser brought back, and act on it."""
    try:
        response = requests.get(
            PAYSTACK_VERIFY_URL.format(reference=reference), timeout=20,
            headers={'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}'},
        )
        response.raise_for_status()
        data = response.json().get('data') or {}
    except (requests.RequestException, ValueError) as exc:
        logger.error('Paystack verify failed for %s: %s', reference, exc)
        return EventRegistration.objects.filter(payment_reference=reference).first()
    return apply_paystack_charge(data)


# --- the activity and the certificate ------------------------------------------

def complete_activity(registration, code, answers):
    """Record the activity and issue the certificate. Returns the certificate or None.

    `answers` is [(question, text), ...]. Raises RegistrationError when the
    activity cannot be accepted.
    """
    setup = registration.event.setup
    if not registration.is_confirmed:
        raise RegistrationError('Your registration is not confirmed yet.')
    if registration.has_completed_activity:
        raise RegistrationError('You have already completed this activity.')
    if setup.activity_missed:
        raise RegistrationError(
            f'The survey closed {setup.event_type.survey_window_hours} hours after the event, '
            'so its certificate and badge can no longer be earned.'
        )
    if not setup.activity_available:
        raise RegistrationError(f'The {setup.activity_name.lower()} is not open.')
    if registration.failed_code_attempts >= MAX_CODE_ATTEMPTS:
        raise RegistrationError(
            'Too many incorrect attendance codes. Please contact the organisers to have this reset.'
        )
    if not setup.code_matches(code):
        EventRegistration.objects.filter(pk=registration.pk).update(
            failed_code_attempts=F('failed_code_attempts') + 1,
        )
        raise RegistrationError(
            "That attendance code is not right. It was announced during the session — "
            "check with the organisers if you missed it."
        )

    with transaction.atomic():
        response = EventResponse.objects.create(registration=registration, code_entered=(code or '').strip())
        EventAnswer.objects.bulk_create([
            EventAnswer(response=response, question=question, prompt=question.prompt, answer=text)
            for question, text in answers
        ])
        # The attendance code is the self check-in, except where the organisers
        # record attendance themselves: there this is feedback and no more.
        if not setup.earned_by_attendance:
            mark_attended(registration, method=EventRegistration.SELF_CHECK_IN)
    return issue_certificate(registration)


# --- attendance ----------------------------------------------------------------

def mark_attended(registration, *, by=None, method=EventRegistration.STAFF):
    """Record that a confirmed registrant attended. Returns True if this call recorded it."""
    if not registration.is_confirmed:
        return False
    now = timezone.now()
    updated = EventRegistration.objects.filter(
        pk=registration.pk, status=EventRegistration.CONFIRMED, attended_at__isnull=True,
    ).update(attended_at=now, attendance_method=method, attendance_marked_by=by)
    registration.refresh_from_db()
    return bool(updated)


def unmark_attended(registration):
    """Undo an attendance mark. A certificate already issued stays; revoke it separately."""
    EventRegistration.objects.filter(pk=registration.pk).update(
        attended_at=None, attendance_method='', attendance_marked_by=None,
    )
    registration.refresh_from_db()


def check_in_by_ticket(event, ticket_id, *, by=None):
    """Door check-in. Returns (registration, message); registration is None when not found."""
    registration = event.registrations.filter(ticket_id__iexact=(ticket_id or '').strip()).first()
    if registration is None:
        return None, 'No registration for this event has that ticket ID.'
    if not registration.is_confirmed:
        return registration, f'{registration.full_name} is not confirmed ({registration.get_status_display()}).'
    if not mark_attended(registration, by=by, method=EventRegistration.DOOR):
        return registration, f'{registration.full_name} was already checked in at {timezone.localtime(registration.attended_at):%H:%M}.'
    return registration, f'{registration.full_name} is checked in.'


# --- certificates ----------------------------------------------------------------

def issue_certificate(registration, *, email=True, by=None):
    """Issue the certificate a registrant has earned. Returns it, or None if they have not.

    Attendance is the condition: no attendance mark, no certificate, however
    the request arrives. Where the category sets a survey window, the survey is
    a condition too, for staff issuing in bulk as much as for the attendee.
    """
    setup = getattr(registration.event, 'setup', None)
    if not setup or not setup.issues_certificates:
        return None
    if not registration.is_confirmed or not registration.attended:
        return None
    if setup.has_survey_window and not registration.has_completed_activity:
        return None
    if EventCertificate.objects.filter(registration=registration).exists():
        return None
    try:
        with transaction.atomic():
            certificate = EventCertificate.objects.create(
                registration=registration,
                participant_name=registration.full_name,
                event_title=registration.event.event_title,
                certificate_title=setup.certificate_title,
                cpd_hours=setup.cpd_hours,
            )
            CertificateLog.objects.create(certificate=certificate, action=CertificateLog.ISSUED, by=by)
    except IntegrityError:
        return None
    if email:
        send_certificate_ready(registration, certificate)
    try:
        from . import awards
        awards.check_professional(registration)
    except Exception:                                    # noqa: BLE001 - the webinar certificate stands regardless
        logger.exception('Could not check the professional certificate for registration %s', registration.pk)
    return certificate


def issue_certificates(event, *, by=None):
    """Bulk issue: everyone marked as attended who has no certificate yet. Returns (issued, emailed)."""
    issued = emailed = 0
    registrations = event.registrations.filter(
        status=EventRegistration.CONFIRMED, attended_at__isnull=False, certificate__isnull=True,
    ).select_related('event__setup')
    for registration in registrations:
        certificate = issue_certificate(registration, by=by)
        if certificate:
            issued += 1
            certificate.refresh_from_db()
            emailed += bool(certificate.emailed_at)
    return issued, emailed


def revoke_certificate(certificate, reason, *, by=None):
    reason = (reason or '').strip()
    if not reason:
        raise ValueError('A reason is required to revoke a certificate.')
    EventCertificate.objects.filter(pk=certificate.pk).update(
        is_revoked=True, revoked_reason=reason, revoked_at=timezone.now(),
    )
    CertificateLog.objects.create(certificate=certificate, action=CertificateLog.REVOKED, reason=reason, by=by)
    certificate.refresh_from_db()


def restore_certificate(certificate, reason, *, by=None):
    reason = (reason or '').strip()
    if not reason:
        raise ValueError('A reason is required to restore a certificate.')
    EventCertificate.objects.filter(pk=certificate.pk).update(is_revoked=False, revoked_reason='', revoked_at=None)
    CertificateLog.objects.create(certificate=certificate, action=CertificateLog.RESTORED, reason=reason, by=by)
    certificate.refresh_from_db()


def reissue_certificate(certificate, reason, *, by=None):
    """Reprint from the current records — a corrected name or title — keep the id, and email it again.

    The id stays the same so a QR code or link already shared keeps working.
    """
    reason = (reason or '').strip()
    if not reason:
        raise ValueError('A reason is required to reissue a certificate.')
    registration = certificate.registration
    setup = registration.event.setup
    EventCertificate.objects.filter(pk=certificate.pk).update(
        participant_name=registration.full_name,
        event_title=registration.event.event_title,
        certificate_title=setup.certificate_title,
        cpd_hours=setup.cpd_hours,
        is_revoked=False, revoked_reason='', revoked_at=None,
        issued_at=timezone.now(),
    )
    CertificateLog.objects.create(certificate=certificate, action=CertificateLog.REISSUED, reason=reason, by=by)
    certificate.refresh_from_db()
    send_certificate_ready(registration, certificate)
    return certificate


# --- email ---------------------------------------------------------------------

def _send(registration, subject, template, context, text, attachments=()):
    html = render_to_string(template, {
        'registration': registration, 'event': registration.event,
        'setup': registration.event.setup, 'year': timezone.localdate().year,
        'registration_url': site_url(registration.get_absolute_url()),
        **context,
    })
    message = build_html_email(subject=subject, html_body=html, to=registration.email, text_body=text)
    for attachment in attachments:
        message.attach(*attachment)
    return send_now(message)


def _when(setup):
    return f"{timezone.localtime(setup.start):%A %d %B %Y, %H:%M}"


def _deadline(setup):
    """The survey's deadline as an email should state it, in Nigerian time, or ''."""
    if not setup.activity_deadline:
        return ''
    return f"{timezone.localtime(setup.activity_deadline):%A %d %B %Y, %H:%M} (Nigerian time)"


def _where(setup):
    """Venue or link, as the email should state it."""
    lines = []
    if setup.mode != setup.ONLINE and setup.event.event_location:
        lines.append(f'Venue: {setup.event.event_location}')
    if setup.mode != setup.IN_PERSON and setup.join_link:
        lines.append(f'Join online: {setup.join_link}')
    return lines


def send_confirmation(registration):
    """The ticket: confirmation, joining details, and the link back to their page."""
    event = registration.event
    setup = event.setup
    lines = [
        f'Hello {registration.first_name},',
        '',
        f'Your place at {event.event_title} is confirmed.',
        f'Ticket ID: {registration.ticket_id}',
        f"When: {_when(setup)}",
    ]
    lines += _where(setup)
    if setup.joining_instructions:
        lines += ['', setup.joining_instructions]
    if setup.has_survey_window and setup.issues_certificates:
        lines += ['', f'To earn your certificate and badge, note the attendance code announced during the session and '
                      f'complete the {setup.activity_name.lower()} by {_deadline(setup)}. '
                      'After that they can no longer be earned.']
    lines += [
        '', 'Your registration page, where your certificate will appear:',
        site_url(registration.get_absolute_url()),
    ]
    ok, error = _send(
        registration, f'Registration confirmed: {event.event_title}',
        'events/emails/confirmation.html',
        {'survey_deadline': _deadline(setup) if setup.has_survey_window else ''}, '\n'.join(lines),
    )
    EventRegistration.objects.filter(pk=registration.pk).update(
        confirmation_sent_at=timezone.now() if ok else None, confirmation_error=error or '',
    )
    return ok, error


def send_activity_invitation(registration):
    """After the session: the activity is open, here is where to do it."""
    setup = registration.event.setup
    name = setup.activity_name.lower()
    earns = setup.issues_certificates and not setup.earned_by_attendance
    deadline = _deadline(setup)
    lines = [
        f'Hello {registration.first_name},',
        '',
        f'Thank you for joining {registration.event.event_title}.',
        f'Complete the short {name}' + (' to receive your certificate:' if earns else ':'),
        site_url(registration.get_absolute_url()),
    ]
    if deadline:
        lines += ['', f'It closes on {deadline}.'
                  + (' After that the certificate and badge can no longer be earned.' if earns else '')]
    if setup.attendance_code:
        lines += ['', 'You will need the attendance code announced during the session.']
    subject = f'Get your certificate: {registration.event.event_title}' if earns \
        else f'How was {registration.event.event_title}?'
    ok, error = _send(
        registration, subject, 'events/emails/activity_invitation.html',
        {'activity_name': name, 'earns': earns, 'deadline': deadline}, '\n'.join(lines),
    )
    if ok:
        EventRegistration.objects.filter(pk=registration.pk).update(survey_invited_at=timezone.now())
    return ok, error


def due_survey_invitations(now=None):
    """Confirmed registrants whose survey window is open and who have been neither invited nor done it."""
    from datetime import timedelta

    now = now or timezone.now()
    longest = EventType.objects.filter(earned_by=EventType.BY_SURVEY).aggregate(Max('survey_window_hours'))
    hours = longest['survey_window_hours__max']
    if not hours:
        return []
    # Narrow in the database, then let the setup decide exactly.
    floor = now - timedelta(hours=hours)
    first_day = (floor - timedelta(days=1)).date()
    just_ended = (
        Q(event__setup__ends_at__gte=floor, event__setup__ends_at__lte=now)
        | Q(event__setup__ends_at__isnull=True) & (
            Q(event__event_date__gte=first_day) | Q(event__event_end_date__gte=first_day))
    )
    candidates = (
        EventRegistration.objects
        .filter(just_ended, status=EventRegistration.CONFIRMED, survey_invited_at__isnull=True,
                response__isnull=True, event__is_published=True, event__setup__is_cancelled=False,
                event__setup__event_type__earned_by=EventType.BY_SURVEY,
                event__setup__event_type__survey_window_hours__isnull=False)
        .select_related('event__setup__event_type')
    )
    return [r for r in candidates if r.event.setup.activity_available]


def send_certificate_ready(registration, certificate):
    """The certificate itself, attached, with the page it can be downloaded from again."""
    from . import badges, certificates

    verify_url = site_url(certificate.get_verify_url())
    badge_url = site_url(certificate.get_badge_url())
    # Members are pointed to their badge; guests are told it waits for them.
    on_show = badges.on_show(badges.holder_of(certificate))
    lines = [
        f'Hello {registration.first_name},',
        '',
        f'Your {certificate.certificate_title} for {certificate.event_title} is attached.',
        f'Certificate ID: {certificate.certificate_id}',
        f'Anyone can check it is genuine at {verify_url}',
        '',
        'You can download it again from your registration page:',
        site_url(registration.get_absolute_url()),
    ]
    lines += ['', "You have also earned this event's badge. It is on your ELTAN dashboard and eProfile, and you can share it from:",
              badge_url] if on_show else ['', 'ELTAN members also get a badge for every webinar on their dashboard and eProfile. '
                                              f"Join, and this one counts: {site_url(reverse('subscribe'))}"]
    attachments = []
    try:
        attachments.append((certificates.filename(certificate), certificates.render(certificate, verify_url),
                            'application/pdf'))
    except Exception:                                    # noqa: BLE001
        # The email still carries the download link; the PDF is a convenience.
        logger.exception('Could not attach certificate %s', certificate.certificate_id)
    ok, error = _send(
        registration, f'Your certificate: {certificate.event_title}',
        'events/emails/certificate_ready.html',
        {'certificate': certificate, 'verify_url': verify_url, 'badge_url': badge_url if on_show else '',
         'subscribe_url': site_url(reverse('subscribe'))},
        '\n'.join(lines), attachments,
    )
    EventCertificate.objects.filter(pk=certificate.pk).update(
        emailed_at=timezone.now() if ok else None, email_error=error or '',
    )
    return ok, error


def send_waitlisted(registration):
    event = registration.event
    lines = [
        f'Hello {registration.first_name},',
        '',
        f'{event.event_title} is full, so you are on the waitlist.',
        'If a place opens we will email you straight away'
        + (' with a link to pay and confirm it.' if registration.amount else ' and confirm it for you.'),
        '',
        'Your registration page:',
        site_url(registration.get_absolute_url()),
    ]
    return _send(
        registration, f'You are on the waitlist: {event.event_title}',
        'events/emails/waitlisted.html', {}, '\n'.join(lines),
    )


def send_place_offered(registration):
    event = registration.event
    lines = [
        f'Hello {registration.first_name},',
        '',
        f'A place has opened at {event.event_title}.',
        f'Pay ₦{registration.amount:,.2f} to confirm it — places go to whoever pays first:',
        site_url(registration.get_absolute_url()),
    ]
    return _send(
        registration, f'A place has opened: {event.event_title}',
        'events/emails/place_offered.html', {}, '\n'.join(lines),
    )


def send_reminder(registration):
    """The day-before reminder. Marks it sent so it goes once."""
    setup = registration.event.setup
    lines = [
        f'Hello {registration.first_name},',
        '',
        f'A reminder that {registration.event.event_title} starts {_when(setup)}.',
        f'Ticket ID: {registration.ticket_id}',
    ]
    lines += _where(setup)
    lines += ['', 'Your registration page:', site_url(registration.get_absolute_url())]
    ok, error = _send(
        registration, f'Tomorrow: {registration.event.event_title}',
        'events/emails/reminder.html', {}, '\n'.join(lines),
    )
    if ok:
        EventRegistration.objects.filter(pk=registration.pk).update(reminder_sent_at=timezone.now())
    return ok, error


def due_reminders(now=None, window=None):
    """Confirmed registrations whose event starts within the window and have had no reminder."""
    from datetime import timedelta

    now = now or timezone.now()
    window = window or timedelta(hours=24)
    # Narrow in the database, then decide exactly with setup.start: a start time
    # when one is set, otherwise the start of the event day.
    starting_soon = (
        Q(event__setup__starts_at__gte=now, event__setup__starts_at__lte=now + window)
        | Q(event__setup__starts_at__isnull=True,
            event__event_date__gte=(now - timedelta(days=1)).date(),
            event__event_date__lte=(now + window + timedelta(days=1)).date())
    )
    candidates = (
        EventRegistration.objects
        .filter(starting_soon, status=EventRegistration.CONFIRMED, reminder_sent_at__isnull=True,
                event__setup__is_cancelled=False, event__is_published=True)
        .select_related('event__setup')
    )
    return [r for r in candidates if now <= r.event.setup.start <= now + window]
