"""What members do on the network, kept apart from the views that trigger it."""

import io
import logging
from datetime import timedelta

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.db.models import Case, Count, Q, Value, When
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
    MEMBERS,
    PUBLIC,
    Comment,
    CommentReaction,
    Profile,
    Reaction,
    Report,
    Update,
)

logger = logging.getLogger(__name__)

RE_REQUEST_AFTER = timedelta(days=30)


class NetworkError(Exception):
    """An action could not go ahead, for a reason worth telling the member."""


# --- who is looking ------------------------------------------------------------

def is_current_member(user):
    from membership.access import is_current_member as current
    return current(user)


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


FEED_ALL = 'all'
FEED_NETWORK = 'network'


def visible_updates(viewer):
    """Every post this viewer may read, honouring each author's "Updates" setting.

    Public posts reach everyone, members-only posts reach current members and
    staff, and "Only me" posts reach nobody but their author.
    """
    allowed = [PUBLIC]
    if viewer_level(viewer) >= VIEWER_MEMBER:
        allowed.append(MEMBERS)
    shown = Update.shown()
    query = Q(author__profile__updates_visibility__in=allowed)
    if viewer.is_authenticated:
        query |= Q(author=viewer)
    return shown.filter(query)


def feed_for(user, scope=FEED_ALL):
    """The feed: everyone's posts this member may see, or only their network's."""
    updates = visible_updates(user)
    if scope == FEED_NETWORK:
        updates = updates.filter(author_id__in=Connection.connected_user_ids(user) | {user.pk})
    return updates.select_related('author__profile')


def can_read(viewer, update):
    return visible_updates(viewer).filter(pk=update.pk).exists()


# --- reactions and comments (PR-9) ------------------------------------------------

def _set_reaction(target, user, kind):
    """Set, change or (with kind=None, or the same kind again) remove a reaction to a post or comment.

    Returns (the member's reaction afterwards or None, whether it is their first).
    """
    existing = target.reactions.filter(user=user).first()
    if existing and (kind is None or kind == existing.kind):
        existing.delete()
        return None, False
    if kind not in dict(Reaction.KIND_CHOICES):
        raise NetworkError('Unknown reaction.')
    if existing:
        existing.kind = kind
        existing.save(update_fields=['kind'])
        return kind, False
    try:
        with transaction.atomic():
            target.reactions.create(user=user, kind=kind)
    except IntegrityError:          # a double click
        target.reactions.filter(user=user).update(kind=kind)
        return kind, False
    return kind, True


def react(user, update, kind):
    """React to a post. Returns the member's reaction afterwards, or None."""
    _active_profile(user, 'react')
    if not can_read(user, update):
        raise NetworkError('This post is not available.')
    kind, is_new = _set_reaction(update, user, kind)
    if is_new and update.author_id != user.pk:
        notify(update.author, Notification.REACTION, user,
               f'{_name(user)} reacted to your post', update.get_absolute_url())
    return kind


def can_read_comment(viewer, comment):
    return can_read(viewer, comment.update) and Comment.shown().filter(pk=comment.pk).exists()


def _comment_url(comment):
    return comment.update.get_absolute_url() + f'#comment-{comment.pk}'


def react_to_comment(user, comment, kind):
    _active_profile(user, 'react')
    if not can_read_comment(user, comment):
        raise NetworkError('This comment is not available.')
    kind, is_new = _set_reaction(comment, user, kind)
    if is_new and comment.author_id != user.pk:
        what = 'reply' if comment.parent_id else 'comment'
        notify(comment.author, Notification.COMMENT_REACTION, user,
               f'{_name(user)} reacted to your {what}', _comment_url(comment))
    return kind


def add_comment(user, update, text, answering=None):
    """Comment on a post, or reply to the comment or reply `answering`."""
    _active_profile(user, 'comment')
    if not can_read(user, update):
        raise NetworkError('This post is not available.')
    if answering and (answering.update_id != update.pk or not can_read_comment(user, answering)):
        raise NetworkError('The comment you are replying to is no longer available.')
    text = (text or '').strip()
    if not text:
        raise NetworkError('Write a reply first.' if answering else 'Write a comment first.')
    if len(text) > 1000:
        raise NetworkError('Comments can be up to 1,000 characters.')
    limits = NetworkSettings.load()
    _within_daily_limit(Comment.objects.filter(author=user), limits.daily_comments, 'comments')
    comment = Comment.objects.create(
        update=update, author=user, text=text,
        parent_id=(answering.parent_id or answering.pk) if answering else None,
        reply_to=answering.author if answering and answering.parent_id else None,
    )
    # One notification each, however many of these someone is.
    told = {user.pk}
    if answering:
        for person, whose in ((answering.author, 'your reply' if answering.parent_id else 'your comment'),
                              (comment.parent.author, 'your comment')):
            if person.pk not in told:
                told.add(person.pk)
                notify(person, Notification.REPLY, user, f'{_name(user)} replied to {whose}', _comment_url(comment))
    if update.author_id not in told:
        notify(update.author, Notification.COMMENT, user,
               f'{_name(user)} replied to a comment on your post' if answering else f'{_name(user)} commented on your post',
               _comment_url(comment))
    return comment


def delete_comment(user, comment):
    """The commenter, or the post's author, may remove a comment."""
    if user.pk not in (comment.author_id, comment.update.author_id):
        raise NetworkError('You can only delete your own comments, or comments on your posts.')
    comment.delete()


def reactions_shown(viewer, target=None):
    """Reactions by members this viewer may be shown, their connections' first.

    To one post or comment, or with no target to every post.
    """
    connected = Connection.connected_user_ids(viewer)
    reactions = target.reactions.all() if target else Reaction.objects.all()
    return reactions.filter(
        user__is_active=True, user__profile__is_published=True, user__profile__is_suspended=False,
    ).select_related('user__profile').order_by(
        Case(When(user=viewer, then=0), When(user_id__in=connected, then=1), default=2), '-created_at', '-pk')


def _tally(reactions, field):
    """{target id: {kind: how many}}"""
    tallies = {}
    for row in reactions.values(field, 'kind').annotate(n=Count('pk')).order_by():
        tallies.setdefault(row[field], {})[row['kind']] = row['n']
    return tallies


def _top_kinds(tally):
    return sorted(tally, key=lambda k: (-tally[k], REACTION_ORDER.index(k)))[:3]


def decorate_comments(comments, viewer):
    """Attach the reaction tally and the viewer's own reaction to comments and replies."""
    ids = [comment.pk for comment in comments]
    reactions = CommentReaction.objects.filter(comment_id__in=ids)
    tallies = _tally(reactions, 'comment_id') if ids else {}
    mine = dict(reactions.filter(user=viewer).values_list('comment_id', 'kind')) if ids and viewer.is_authenticated else {}
    for comment in comments:
        tally = tallies.get(comment.pk, {})
        comment.reaction_total = sum(tally.values())
        comment.reaction_top = _top_kinds(tally)
        comment.my_reaction = mine.get(comment.pk)
        if not hasattr(comment, 'thread'):
            comment.thread = []
    return comments


REACTION_ORDER = [kind for kind, _ in Reaction.KIND_CHOICES]


def decorate(updates, viewer, comments_per_post=2):
    """Attach what a post card shows: reaction tally, the viewer's reaction, comments.

    A few queries for a whole page of posts rather than a few per post.
    """
    updates = list(updates)
    ids = [u.pk for u in updates]
    if not ids:
        return updates
    tallies = _tally(Reaction.objects.filter(update_id__in=ids), 'update_id')
    mine, known = {}, {}
    if viewer.is_authenticated:
        mine = dict(Reaction.objects.filter(update_id__in=ids, user=viewer).values_list('update_id', 'kind'))
        connected = Connection.connected_user_ids(viewer)
        if connected and tallies:
            for reaction in reactions_shown(viewer).filter(update_id__in=ids, user_id__in=connected):
                known.setdefault(reaction.update_id, []).append(reaction.user.profile.full_name)
    posts = {update.pk: update for update in updates}
    threads, totals = {}, {}
    found = Comment.shown().filter(update_id__in=ids).select_related('author__profile', 'reply_to__profile')
    first = {}
    for comment in found.order_by('created_at', 'pk'):
        comment.update, comment.thread = posts[comment.update_id], []
        totals[comment.update_id] = totals.get(comment.update_id, 0) + 1
        if comment.parent_id is None:
            first[comment.pk] = comment
            threads.setdefault(comment.update_id, []).append(comment)
        elif comment.parent_id in first:
            first[comment.parent_id].thread.append(comment)
    for update in updates:
        tally = tallies.get(update.pk, {})
        update.reaction_total = sum(tally.values())
        update.reaction_kinds = [
            (kind, Reaction.ICONS[kind]) for kind in _top_kinds(tally)
        ]
        update.reaction_names = known.get(update.pk, [])[:2]      # connections who reacted
        update.my_reaction = mine.get(update.pk)
        update.my_reaction_label = dict(Reaction.KIND_CHOICES).get(update.my_reaction, 'Like')
        update.my_reaction_icon = Reaction.ICONS.get(update.my_reaction, 'thumb_up')
        started = threads.get(update.pk, [])
        update.comment_total = totals.get(update.pk, 0)         # with replies
        update.thread_total = len(started)
        update.recent_comments = started if comments_per_post is None else started[max(0, len(started) - comments_per_post):]
        update.visibility = update.author.profile.updates_visibility
    decorate_comments([c for u in updates for start in u.recent_comments for c in (start, *start.thread)], viewer)
    return updates


def people_you_may_know(user, limit=4):
    """Published members not yet connected, closest first: same institution, state, levels."""
    mine = Profile.objects.filter(user=user).first()
    exclude = Connection.objects.filter(Q(requester=user) | Q(recipient=user))
    excluded_ids = set(exclude.values_list('requester_id', flat=True)) | set(exclude.values_list('recipient_id', flat=True)) | {user.pk}
    candidates = Profile.objects.filter(is_published=True, is_suspended=False, user__is_active=True).exclude(
        user_id__in=excluded_ids,
    ).select_related('user')
    if mine is None:
        return list(candidates.order_by('-updated_at')[:limit])
    score = Value(0)
    if mine.institution:
        score = score + Case(When(institution__iexact=mine.institution, then=3), default=0)
    if mine.state:
        score = score + Case(When(state=mine.state, then=2), default=0)
    for level in mine.teaching_level_list[:3]:
        score = score + Case(When(teaching_levels__contains=level, then=1), default=0)
    return list(candidates.annotate(score=score).order_by('-score', '-photo', '-updated_at')[:limit])


# --- reports (PR-11) -------------------------------------------------------------

def report(reporter, *, reason, details='', profile=None, update=None, comment=None):
    limits = NetworkSettings.load()
    _within_daily_limit(Report.objects.filter(reporter=reporter), limits.daily_reports, 'reports')
    if profile is not None and profile.user_id == reporter.pk:
        raise NetworkError('You cannot report your own profile.')
    if update is not None and update.author_id == reporter.pk:
        raise NetworkError('You cannot report your own post.')
    if comment is not None and comment.author_id == reporter.pk:
        raise NetworkError('You cannot report your own comment.')
    already = Report.objects.filter(
        reporter=reporter, profile=profile, update=update, comment=comment, status=Report.OPEN,
    ).first()
    return already or Report.objects.create(
        reporter=reporter, profile=profile, update=update, comment=comment,
        reason=reason, details=(details or '').strip(),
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
        'user': user, 'year': timezone.localdate().year, 'site_url': settings.SITE_URL,
        'connections_url': _site(_connections_url()), **context,
    })
    ok, error = send_now(build_html_email(subject=subject, html_body=html, to=user.email, text_body=text))
    if not ok:
        logger.warning('Network email to %s failed: %s', user.email, error)
    return ok, error
