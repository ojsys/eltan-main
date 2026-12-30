"""Awards: the Yearly Professional Certificate, and special awards admins give.

The yearly certificate is for ELTAN members. It is checked every time a webinar
certificate is issued and every time a membership payment is confirmed: the
moment a current member holds the required number of webinar badges from one
calendar year (counted by when each webinar was held, including any earned
before they joined), it is issued and emailed. Nothing is taken back if a webinar certificate is later revoked;
an admin decides that, by revoking the award too.
"""

import logging
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from membership.email_utils import build_html_email, send_now

from .models import Award, AwardCertificate, EventCertificate

logger = logging.getLogger(__name__)

WEBINAR = 'webinar'


def _identity(user=None, email=''):
    email = (email or (user.email if user else '') or '').strip().lower()
    return user, email


def webinar_certificates(year, user=None, email=''):
    """Valid webinar certificates from webinars held in `year`, for a member and/or an address."""
    user, email = _identity(user, email)
    who = Q()
    if user:
        who |= Q(registration__user=user)
    if email:
        who |= Q(registration__email=email)
    if not who:
        return EventCertificate.objects.none()
    return (
        EventCertificate.objects.filter(who, is_revoked=False,
                                        registration__event__setup__event_type__slug=WEBINAR,
                                        registration__event__event_date__year=year)
        .select_related('registration__event')
    )


def held_by(award, user=None, email=''):
    user, email = _identity(user, email)
    who = Q()
    if user:
        who |= Q(user=user)
    if email:
        who |= Q(email=email)
    return award.certificates.filter(who).first() if who else None


def check_professional(registration):
    """After a webinar certificate: issue the year's professional certificate if it is now earned."""
    event = registration.event
    setup = getattr(event, 'setup', None)
    if not setup or not setup.event_type_id or setup.event_type.slug != WEBINAR:
        return None
    return issue_professional(event.event_date.year, user=registration.user, email=registration.email,
                              name=registration.full_name)


def issue_professional(year, *, user=None, email='', name='', by=None, send=True):
    """Issue the yearly certificate to one person if they qualify and do not hold it. Returns it or None."""
    from account.models import CustomUser
    from membership.access import is_current_member

    user, email = _identity(user, email)
    if user is None and email:
        # A guest registration: the account with that address, if they have one.
        user = CustomUser.objects.filter(email__iexact=email, is_active=True).first()
    if not is_current_member(user):
        return None
    award = Award.professional_for(year)
    if not award.is_active:
        return None
    user, email = _identity(user, user.email)
    if held_by(award, user, email):
        return None
    certificates = list(webinar_certificates(year, user, email))
    count = len({c.registration.event_id for c in certificates})
    if count < award.required_badges:
        return None
    hours = sum((c.cpd_hours or Decimal('0') for c in certificates), Decimal('0'))
    try:
        with transaction.atomic():
            certificate = AwardCertificate.objects.create(
                award=award, user=user, email=email, recipient_name=name,
                subject=f'{count} monthly webinars in {year}',
                cpd_hours=hours or None, webinar_count=count, issued_by=by,
            )
    except IntegrityError:
        return None
    if send:
        send_award(certificate)
    return certificate


def professional_candidates(year):
    """Everyone with at least one webinar certificate in `year`: (user, email, name), one per person."""
    seen, people = set(), []
    rows = (EventCertificate.objects.filter(is_revoked=False, registration__event__setup__event_type__slug=WEBINAR,
                                            registration__event__event_date__year=year)
            .select_related('registration__user'))
    for c in rows:
        r = c.registration
        key = ('u', r.user_id) if r.user_id else ('e', r.email)
        if key not in seen:
            seen.add(key)
            people.append((r.user, r.email, r.full_name))
    return people


def issue_professional_for_year(year, *, by=None):
    """Catch up: issue the year's certificate to everyone who qualifies. Returns how many were issued."""
    return sum(1 for user, email, name in professional_candidates(year)
               if issue_professional(year, user=user, email=email, name=name, by=by))


def progress(user, year=None):
    """Where a member stands towards this year's certificate, for the dashboard."""
    year = year or timezone.localdate().year
    award = Award.objects.filter(kind=Award.PROFESSIONAL, year=year).first()
    required = award.required_badges if award else Award._meta.get_field('required_badges').default
    if award and not award.is_active:
        return None
    held = held_by(award, user) if award else None
    if held and held.is_revoked:
        held = None
    count = len({c.registration.event_id for c in webinar_certificates(year, user)})
    from membership.access import is_current_member

    return {'year': year, 'required': required, 'count': min(count, required), 'earned': bool(held),
            'member': is_current_member(user), 'certificateId': held.certificate_id if held else None}


def on_membership_confirmed(user):
    """A membership was just paid for: issue this year's certificate if their badges already earn it."""
    return issue_professional(timezone.localdate().year, user=user)


def awards_for(user):
    """The member's valid awards, newest first."""
    user, email = _identity(user)
    who = Q(user=user)
    if email:
        who |= Q(email=email)
    return AwardCertificate.objects.filter(who, is_revoked=False).select_related('award').order_by('-issued_at')


# --- revoking -------------------------------------------------------------------

def revoke(certificate, reason):
    reason = (reason or '').strip()
    if not reason:
        raise ValueError('A reason is required to revoke an award.')
    AwardCertificate.objects.filter(pk=certificate.pk).update(
        is_revoked=True, revoked_reason=reason, revoked_at=timezone.now())
    certificate.refresh_from_db()


# --- email ----------------------------------------------------------------------

def send_award(certificate):
    """The certificate, attached, with links to download it again and to share the badge."""
    from django.template.loader import render_to_string

    from . import certificates
    from .services import site_url

    if not certificate.email:
        return False, 'No email address'
    verify_url = site_url(certificate.get_verify_url())
    badge_url = site_url(certificate.get_badge_url())
    download_url = site_url(certificate.get_download_url())
    first_name = (certificate.user.first_name if certificate.user else '') or certificate.recipient_name.split(' ')[0]
    subject = f'Your {certificate.certificate_title}'
    context = {'certificate': certificate, 'first_name': first_name, 'verify_url': verify_url,
               'badge_url': badge_url, 'download_url': download_url, 'year': timezone.localdate().year}
    text = '\n'.join([
        f'Hello {first_name},', '',
        f'Congratulations. Your {certificate.certificate_title} is attached.',
        f'Certificate ID: {certificate.certificate_id}. Anyone can check it at {verify_url}', '',
        f'Download it again: {download_url}',
        f'Your badge, to share: {badge_url}',
    ])
    message = build_html_email(subject=subject, to=certificate.email, text_body=text,
                               html_body=render_to_string('events/emails/award_ready.html', context))
    try:
        message.attach(certificates.filename(certificate), certificates.render_award(certificate, verify_url),
                       'application/pdf')
    except Exception:                                    # noqa: BLE001 - the link still works
        logger.exception('Could not attach award %s', certificate.certificate_id)
    ok, error = send_now(message)
    AwardCertificate.objects.filter(pk=certificate.pk).update(
        emailed_at=timezone.now() if ok else None, email_error=error or '')
    return ok, error
