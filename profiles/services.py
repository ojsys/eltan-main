"""What members do on the network, kept apart from the views that trigger it."""

import io
import logging
from datetime import timedelta

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.template.loader import render_to_string
from django.utils import timezone
from PIL import Image, ImageOps

from membership.email_utils import build_html_email, send_now
from membership.models import Subscription

from .models import (
    VIEWER_MEMBER,
    VIEWER_OWNER,
    VIEWER_PUBLIC,
    Connection,
    NetworkSettings,
    Notification,
    Profile,
    Report,
    Update,
)

logger = logging.getLogger(__name__)

RE_REQUEST_AFTER = timedelta(days=30)


class NetworkError(Exception):
    """An action could not go ahead, for a reason worth telling the member."""


# --- who is looking ------------------------------------------------------------

def is_current_member(user):
    if not user or not user.is_authenticated:
        return False
    today = timezone.localdate()
    return Subscription.objects.filter(
        user=user, payment_status='paid', start_date__lte=today, end_date__gte=today,
    ).exists()


def viewer_level(viewer, profile=None):
    """How much of a profile this viewer may see: public, member, or owner."""
    if profile is not None and viewer.is_authenticated and viewer.pk == profile.user_id:
        return VIEWER_OWNER
    if viewer.is_authenticated and (viewer.is_staff or is_current_member(viewer)):
        return VIEWER_MEMBER
    return VIEWER_PUBLIC


def can_publish(user):
    """(allowed, reason)."""
    if NetworkSettings.load().publishing_requires_membership and not (
        user.is_staff or Subscription.objects.filter(user=user, payment_status='paid').exists()
    ):
        return False, (
            'Profiles in the ELTAN directory are for ELTAN members. '
            'Subscribe, and you can publish your profile as soon as your payment is confirmed.'
        )
    return True, ''


def publish(profile):
    allowed, reason = can_publish(profile.user)
    if not allowed:
        raise NetworkError(reason)
    if profile.is_suspended:
        raise NetworkError('This profile is suspended. Please contact ELTAN.')
    profile.is_published = True
    profile.published_at = profile.published_at or timezone.now()
    profile.save(update_fields=['is_published', 'published_at', 'updated_at'])


def unpublish(profile):
    profile.is_published = False
    profile.save(update_fields=['is_published', 'updated_at'])


def _active_profile(user, action):
    """The acting member's profile, which must be published and not suspended."""
    profile = Profile.objects.filter(user=user).first()
    if profile is None or not profile.is_published:
        raise NetworkError(f'Publish your profile first, so members can see who wants to {action}.')
    if profile.is_suspended:
        raise NetworkError('Your profile is suspended. Please contact ELTAN.')
    return profile


def _within_daily_limit(queryset, limit, what):
    if queryset.filter(created_at__gte=timezone.now() - timedelta(days=1)).count() >= limit:
        raise NetworkError(f'You have reached today\'s limit for {what}. Please try again tomorrow.')


# --- connections (PR-6) ----------------------------------------------------------

def request_connection(sender, recipient_profile):
    """Send a connection request. Returns the Connection."""
    _active_profile(sender, 'connect')
    recipient = recipient_profile.user
    if recipient.pk == sender.pk:
        raise NetworkError('You cannot connect with yourself.')
    if not recipient_profile.is_visible:
        raise NetworkError('This profile is not available.')

    existing = Connection.between(sender, recipient)
    if existing:
        if existing.status == Connection.ACCEPTED:
            return existing
        if existing.status == Connection.PENDING:
            if existing.recipient_id == sender.pk:
                # They asked first: asking back is accepting.
                return respond(existing, sender, accept=True)
            return existing
        # Declined: the person who was declined may ask again after a while, not at once.
        if existing.requester_id == sender.pk and existing.responded_at and (
            timezone.now() - existing.responded_at < RE_REQUEST_AFTER
        ):
            raise NetworkError('You cannot send another request to this member yet.')

    limits = NetworkSettings.load()
    _within_daily_limit(Connection.objects.filter(requester=sender), limits.daily_connection_requests,
                        'connection requests')
    if existing:
        existing.delete()
    try:
        with transaction.atomic():
            connection = Connection.objects.create(requester=sender, recipient=recipient)
    except IntegrityError:
        return Connection.between(sender, recipient)
    notify(
        recipient, Notification.CONNECTION_REQUEST, sender,
        f'{_name(sender)} wants to connect with you.', _connections_url(),
    )
    _email(
        recipient, f'{_name(sender)} wants to connect on ELTAN',
        'profiles/emails/connection_request.html', {'sender': sender, 'sender_profile': sender.profile},
        f'{_name(sender)} wants to connect with you on ELTAN.\n\nRespond here: {_site(_connections_url())}',
    )
    return connection


def respond(connection, user, *, accept):
    """Accept or decline a request sent to `user`."""
    if connection.recipient_id != user.pk or connection.status != Connection.PENDING:
        raise NetworkError('That request is no longer waiting for you.')
    connection.status = Connection.ACCEPTED if accept else Connection.DECLINED
    connection.responded_at = timezone.now()
    connection.save(update_fields=['status', 'responded_at'])
    if accept:
        requester = connection.requester
        notify(
            requester, Notification.CONNECTION_ACCEPTED, user,
            f'{_name(user)} accepted your connection request.', _profile_url(user),
        )
        _email(
            requester, f'{_name(user)} accepted your connection on ELTAN',
            'profiles/emails/connection_accepted.html', {'sender': user, 'sender_profile': user.profile},
            f'{_name(user)} accepted your connection request on ELTAN.\n\n{_site(_profile_url(user))}',
        )
    return connection


def remove_connection(user, other):
    """Remove a connection, or withdraw a pending request the user sent."""
    connection = Connection.between(user, other)
    if connection is None:
        return False
    if connection.status == Connection.ACCEPTED or (
        connection.status == Connection.PENDING and connection.requester_id == user.pk
    ):
        connection.delete()
        return True
    return False


def connection_count(user):
    return len(Connection.connected_user_ids(user))


# --- updates (PR-8) ----------------------------------------------------------------

MAX_UPDATE_IMAGE = 1600


def post_update(author, text, image=None, link=''):
    _active_profile(author, 'post')
    text = (text or '').strip()
    if not text:
        raise NetworkError('Write something to post.')
    limits = NetworkSettings.load()
    _within_daily_limit(Update.objects.filter(author=author), limits.daily_updates, 'updates')
    update = Update(author=author, text=text, link=link or '', is_approved=not limits.updates_need_approval)
    if image:
        update.image.save(*shrink_image(image, MAX_UPDATE_IMAGE), save=False)
    update.save()
    return update


def feed_for(user):
    """The member's own updates and their connections'."""
    authors = Connection.connected_user_ids(user) | {user.pk}
    return Update.shown().filter(author_id__in=authors).select_related('author__profile')


# --- reports (PR-11) -------------------------------------------------------------

def report(reporter, *, reason, details='', profile=None, update=None):
    limits = NetworkSettings.load()
    _within_daily_limit(Report.objects.filter(reporter=reporter), limits.daily_reports, 'reports')
    if profile is not None and profile.user_id == reporter.pk:
        raise NetworkError('You cannot report your own profile.')
    if update is not None and update.author_id == reporter.pk:
        raise NetworkError('You cannot report your own update.')
    already = Report.objects.filter(
        reporter=reporter, profile=profile, update=update, status=Report.OPEN,
    ).first()
    return already or Report.objects.create(
        reporter=reporter, profile=profile, update=update, reason=reason, details=(details or '').strip(),
    )


def resolve_report(report_obj, *, by, status, note=''):
    report_obj.status = status
    report_obj.handled_by = by
    report_obj.handled_at = timezone.now()
    report_obj.action_note = note
    report_obj.save(update_fields=['status', 'handled_by', 'handled_at', 'action_note'])


# --- images ------------------------------------------------------------------------

def shrink_image(upload, longest_side, quality=82):
    """(filename, ContentFile): the upload re-encoded, resized and stripped of metadata.

    Re-encoding also means what is stored is a real image, whatever the upload
    claimed to be, and phone photos lose the GPS position in their EXIF data.
    """
    image = Image.open(upload)
    image = ImageOps.exif_transpose(image)
    image.thumbnail((longest_side, longest_side), Image.LANCZOS)
    has_alpha = image.mode in ('RGBA', 'LA') or (image.mode == 'P' and 'transparency' in image.info)
    out = io.BytesIO()
    if has_alpha:
        image.convert('RGBA').save(out, format='PNG', optimize=True)
        extension = 'png'
    else:
        image.convert('RGB').save(out, format='JPEG', quality=quality, optimize=True, progressive=True)
        extension = 'jpg'
    stem = (getattr(upload, 'name', '') or 'image').rsplit('/', 1)[-1].rsplit('.', 1)[0][:40] or 'image'
    return f'{stem}.{extension}', ContentFile(out.getvalue())


# --- notifications (PR-10) ---------------------------------------------------------

def notify(user, kind, actor, message, url=''):
    return Notification.objects.create(user=user, kind=kind, actor=actor, message=message, url=url)


def unread_count(user):
    if not user.is_authenticated:
        return 0
    return Notification.objects.filter(user=user, read_at__isnull=True).count()


def _name(user):
    return f'{user.first_name} {user.last_name}'.strip() or 'An ELTAN member'


def _site(path):
    return f'{settings.SITE_URL}{path}'


def _connections_url():
    from django.urls import reverse
    return reverse('profiles:connections')


def _profile_url(user):
    profile = getattr(user, 'profile', None)
    return profile.get_absolute_url() if profile else ''


def _email(user, subject, template, context, text):
    if not user.email:
        return False, 'No email address'
    html = render_to_string(template, {
        'user': user, 'year': timezone.now().year, 'site_url': settings.SITE_URL,
        'connections_url': _site(_connections_url()), **context,
    })
    ok, error = send_now(build_html_email(subject=subject, html_body=html, to=user.email, text_body=text))
    if not ok:
        logger.warning('Network email to %s failed: %s', user.email, error)
    return ok, error
