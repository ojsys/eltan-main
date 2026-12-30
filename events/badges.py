"""Badges: what an attendee shows for the events they took part in.

A badge is not a separate record. It is the face of an event certificate, read
from the certificate every time, so a revoked certificate takes its badge with
it and nothing has to be kept in step. Its look comes from the event: its own
artwork, else its type's artwork, else a badge drawn in the type's colour.
"""

import logging

from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from frontend.serializers import media_url

from .models import EventCertificate, EventSetup

logger = logging.getLogger(__name__)

WEBINAR = 'webinar'


def _setup(event):
    try:
        return event.setup
    except EventSetup.DoesNotExist:
        return None


def badge(certificate):
    """One badge as props for the React pages (components/EventBadge)."""
    event = certificate.registration.event
    setup = _setup(event)
    event_type = setup.event_type if setup and setup.event_type_id else None
    image = (media_url(setup.badge_image) if setup else None) or (media_url(event_type.badge_image) if event_type else None)
    return {
        'id': certificate.certificate_id,
        'title': certificate.event_title,
        'kind': event_type.name if event_type else 'Event',
        'kindSlug': event_type.slug if event_type else '',
        'label': (setup.badge_label if setup else '') or (event_type.name if event_type else 'ELTAN event'),
        'colour': event_type.badge_colour if event_type else 'orange',
        'icon': event_type.icon if event_type else 'calendar',
        'image': image,
        'held': event.event_date,
        'cpdHours': float(certificate.cpd_hours) if certificate.cpd_hours else None,
        'url': certificate.get_badge_url(),
        'verifyUrl': certificate.get_verify_url(),
    }


def award_badge(certificate):
    """An award's badge: a gold seal, the same shape of props as an event badge."""
    award = certificate.award
    professional = award.is_professional
    issued = timezone.localtime(certificate.issued_at).date()
    return {
        'id': certificate.certificate_id,
        'title': certificate.certificate_title + (f' {award.year}' if professional and award.year else ''),
        'kind': 'Professional certificate' if professional else 'Award',
        'kindSlug': 'professional' if professional else 'award',
        'label': award.badge_label or ('Professional' if professional else 'Award'),
        'colour': 'gold',
        'image': media_url(award.badge_image),
        'held': issued,
        'ribbon': str(award.year) if professional and award.year else None,
        'citation': certificate.citation,
        'webinarCount': certificate.webinar_count,
        'cpdHours': float(certificate.cpd_hours) if certificate.cpd_hours else None,
        'url': certificate.get_badge_url(),
        'verifyUrl': certificate.get_verify_url(),
    }


def holder_of(certificate):
    """The account an event or award certificate belongs to: the one it was issued to, or the one with its email."""
    from account.models import CustomUser

    user = certificate.registration.user if hasattr(certificate, 'registration') else certificate.user
    if user is None:
        email = certificate.registration.email if hasattr(certificate, 'registration') else certificate.email
        user = CustomUser.objects.filter(email__iexact=email, is_active=True).first() if email else None
    return user


def on_show(user):
    """Badges are shown — dashboard, eProfile, badge pages — for members only. Guests keep them for later."""
    from membership.access import has_member_access

    return has_member_access(user)


def certificates_for(user):
    """The user's valid event certificates, newest event first.

    Matched on the account and on the email address, since someone may have
    registered as a guest before they joined.
    """
    return (
        EventCertificate.objects
        .filter(Q(registration__user=user) | Q(registration__email=(user.email or '').lower()),
                is_revoked=False)
        .select_related('registration__event__setup__event_type')
        .order_by('-registration__event__event_date', '-issued_at')
    )


def badges_for(user):
    """Awards first, the rarer and harder-won, then event badges, newest first."""
    from .awards import awards_for

    if not on_show(user):
        return []
    try:
        return ([award_badge(c) for c in awards_for(user)]
                + [badge(certificate) for certificate in certificates_for(user)])
    except Exception:                                    # noqa: BLE001 - a badge shelf never breaks a page
        logger.exception('Could not load badges for user %s', user.pk)
        return []


def webinar_progress(badges, year=None):
    """The year's monthly webinars, month by month, against the badges the user earned.

    Each month is 'earned' (a webinar badge from that month), 'missed' (a
    webinar was held and is over), 'upcoming' (one is scheduled), or 'none'.
    Only published, not cancelled, certificate-issuing webinars count. Returns
    None in a year with no webinars at all.
    """
    today = timezone.localdate()
    year = year or today.year
    dates = list(EventSetup.objects.filter(
        event_type__slug=WEBINAR, event__is_published=True, is_cancelled=False, issues_certificates=True,
        event__event_date__year=year,
    ).values_list('event__event_date', flat=True))
    if not dates:
        return None
    earned_months = {b['held'].month for b in badges if b['kindSlug'] == WEBINAR and b['held'].year == year}
    held_months = {d.month for d in dates if d <= today}
    upcoming_months = {d.month for d in dates if d > today}
    months = []
    for month in range(1, 13):
        if month in earned_months:
            state = 'earned'
        elif month in held_months:
            state = 'missed'
        elif month in upcoming_months:
            state = 'upcoming'
        else:
            state = 'none'
        months.append({'month': month, 'state': state})
    held = sum(1 for d in dates if d <= today)
    earned = sum(1 for b in badges if b['kindSlug'] == WEBINAR and b['held'].year == year)
    return {'year': year, 'held': held, 'earned': min(earned, held) if held else earned, 'months': months}
