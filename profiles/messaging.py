"""Private messages between members, direct and in groups: the rules, in one place.

Who can write to whom
  * The sender is a current member (or staff) with a published, unsuspended eProfile.
  * The recipient has a visible eProfile and an active account.
  * Neither has blocked the other.
  * To *start* a conversation, the recipient's setting must allow it: any member,
    or only their connections. Once they have written back, replies are always
    allowed, so changing the setting later never strands a conversation.

Groups
  * Started by a member with two or more people they could each message directly;
    the same test applies to anyone added later. Up to Conversation.MAX_GROUP_SIZE.
  * Anyone in the group can add people and rename it; its admins (the creator, to
    begin with) can remove people. Anyone can leave. If the last admin leaves, the
    longest-standing member takes over.
  * People added later see messages from when they joined. People who leave keep
    what was said while they were there, and nothing after.

Reading is open to the people in a conversation for as long as their account
exists, member or not; sending is the members' part.

There is no live connection on the hosting (Passenger gives each request its own
worker, so held-open connections would exhaust them). Pages ask for changes
instead: often while someone is actively chatting, rarely when they are not.
"""

import logging
import mimetypes
import os
from datetime import timedelta

from django.db import IntegrityError, models, transaction
from django.utils import timezone

from membership.access import has_member_access

from . import services
from .models import Block, Connection, Conversation, Message, NetworkSettings, Participant, Profile, Report
from .services import NetworkError

logger = logging.getLogger(__name__)

MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024
ATTACHMENT_TYPES = {
    '.pdf': 'application/pdf', '.doc': 'application/msword',
    '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    '.ppt': 'application/vnd.ms-powerpoint',
    '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
    '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp',
}
IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
UNSEND_WINDOW = timedelta(hours=1)
TYPING_LEASE = timedelta(seconds=6)


def _name(user):
    return services._name(user)


# --- who may write ---------------------------------------------------------------

def _sender_problem(sender):
    if not has_member_access(sender):
        return 'Messaging is for ELTAN members. Renew your membership to send messages.'
    mine = Profile.objects.filter(user=sender).first()
    if mine is None or not mine.is_published:
        return 'Publish your eProfile first, so members can see who is writing to them.'
    if mine.is_suspended:
        return 'Your profile is suspended. Please contact ELTAN.'
    return ''


def _reach_problem(sender, recipient, replied=False):
    """Whether `sender` may reach `recipient` at all: their profile, blocks, their privacy choice."""
    if recipient is None or recipient.pk == sender.pk:
        return 'You cannot message yourself.'
    theirs = Profile.objects.filter(user=recipient).first()
    if theirs is None or not theirs.is_visible:
        return f'{_name(recipient)} is not receiving messages.'
    if Block.between(sender, recipient):
        return f'You cannot message {theirs.full_name}.'
    if (not replied and theirs.message_privacy == Profile.MESSAGES_FROM_CONNECTIONS
            and recipient.pk not in Connection.connected_user_ids(sender)):
        return f'{theirs.full_name} receives messages from their connections only. Connect first.'
    return ''


def why_cannot_send(sender, recipient, conversation=None):
    """'' when `sender` may send to `recipient` directly now, otherwise the reason to show them."""
    if recipient is None or recipient.pk == sender.pk:
        return 'You cannot message yourself.'
    replied = bool(conversation and conversation.messages.filter(sender=recipient).exists())
    return _sender_problem(sender) or _reach_problem(sender, recipient, replied)


def why_cannot_post(sender, conversation):
    """'' when `sender` may post in `conversation` now."""
    if not conversation.is_group:
        return why_cannot_send(sender, conversation.other(sender), conversation)
    if not conversation.is_active_member(sender):
        return 'You are no longer in this group.'
    return _sender_problem(sender)


def can_start(sender, recipient):
    return not why_cannot_send(sender, recipient, Conversation.between(sender, recipient))


# --- conversations ---------------------------------------------------------------

def _state(conversation, user):
    state, _ = Participant.objects.get_or_create(conversation=conversation, user=user)
    return state


def get_or_start(sender, recipient):
    conversation = Conversation.between(sender, recipient)
    if conversation:
        return conversation, False
    first, second = Conversation.ordered(sender, recipient)
    try:
        with transaction.atomic():
            conversation = Conversation.objects.create(user_a=first, user_b=second)
    except IntegrityError:
        return Conversation.between(sender, recipient), False
    for user in (first, second):
        _state(conversation, user)
    return conversation, True


def _check_attachment(upload):
    if upload is None:
        return
    extension = os.path.splitext(upload.name or '')[1].lower()
    if extension not in ATTACHMENT_TYPES:
        raise NetworkError('Attach a PDF, Word or PowerPoint document, or a photo (JPG, PNG, WebP).')
    if upload.size > MAX_ATTACHMENT_BYTES:
        raise NetworkError('Attachments can be up to 5 MB.')


def _check_body(body, attachment):
    if not body and attachment is None:
        raise NetworkError('Write a message first.')
    if len(body) > 4000:
        raise NetworkError('Messages can be up to 4,000 characters.')
    _check_attachment(attachment)


def _within_message_limit(sender):
    limits = NetworkSettings.load()
    since = timezone.now() - timedelta(days=1)
    if Message.objects.filter(sender=sender, kind=Message.TEXT, created_at__gte=since).count() >= limits.daily_messages:
        raise NetworkError("You have reached today's limit for messages. Please try again tomorrow.")
    return limits, since


def _within_new_conversation_limit(sender, limits, since):
    recent = Conversation.objects.filter(created_at__gte=since).filter(
        models.Q(user_a=sender) | models.Q(user_b=sender) | models.Q(created_by=sender))
    started = sum(1 for c in recent
                  if c.created_by_id == sender.pk
                  or ((first := c.messages.order_by('created_at', 'pk').first()) and first.sender_id == sender.pk))
    if started >= limits.daily_new_conversations:
        raise NetworkError("You have reached today's limit for new conversations. Please try again tomorrow.")


def send(sender, recipient, body, attachment=None):
    """A direct message, starting the conversation if need be. Returns the Message."""
    body = (body or '').strip()
    _check_body(body, attachment)
    conversation = Conversation.between(sender, recipient)
    reason = why_cannot_send(sender, recipient, conversation)
    if reason:
        raise NetworkError(reason)
    limits, since = _within_message_limit(sender)
    if conversation is None or not conversation.messages.exists():
        _within_new_conversation_limit(sender, limits, since)
    conversation, _ = get_or_start(sender, recipient)
    return _post(sender, conversation, body, attachment)


def post(sender, conversation, body, attachment=None):
    """A message in an existing conversation, direct or group."""
    if not conversation.is_group:
        return send(sender, conversation.other(sender), body, attachment)
    body = (body or '').strip()
    _check_body(body, attachment)
    reason = why_cannot_post(sender, conversation)
    if reason:
        raise NetworkError(reason)
    _within_message_limit(sender)
    return _post(sender, conversation, body, attachment)


def _post(sender, conversation, body, attachment=None, kind=Message.TEXT):
    message = Message(conversation=conversation, sender=sender, body=body, kind=kind)
    if attachment is not None:
        message.attachment_name = os.path.basename(attachment.name)[:200]
        message.attachment.save(attachment.name, attachment, save=False)
    message.save()
    now = message.created_at
    Conversation.objects.filter(pk=conversation.pk).update(last_message_at=now, last_sender=sender)
    active = Participant.objects.filter(conversation=conversation, left_at__isnull=True)
    active.update(archived=False)
    active.filter(user=sender).update(last_read_at=now, typing_until=None)
    if kind == Message.TEXT:
        for state in active.exclude(user=sender).select_related('user'):
            _email_if_first_unread(conversation, sender, state, message)
    return message


def _email_if_first_unread(conversation, sender, state, message):
    """One email per unread stretch, never one per message."""
    recipient = state.user
    profile = Profile.objects.filter(user=recipient).first()
    if not profile or not profile.message_emails:
        return
    if state.emailed_at and (state.last_read_at is None or state.emailed_at > state.last_read_at):
        return
    Participant.objects.filter(pk=state.pk).update(emailed_at=timezone.now())
    from django.urls import reverse

    name = _name(sender)
    where = f' in “{title_for(conversation, recipient)}”' if conversation.is_group else ''
    url = services._site(reverse('profiles:conversation', args=[conversation.pk]))
    preview = message.body[:280] or f'Sent a file: {message.attachment_name}'
    try:
        services._email(
            recipient, f'New message from {name}{where}', 'profiles/emails/new_message.html',
            {'sender_name': name, 'where': where, 'preview': preview, 'conversation_url': url,
             'settings_url': services._site(reverse('profiles:privacy'))},
            f'{name} sent you a message{where} on ELTAN eProfiles:\n\n{preview}\n\nReply: {url}',
        )
    except Exception:                                    # noqa: BLE001 - the message is sent regardless
        logger.exception('Could not email message notice to user %s', recipient.pk)


# --- groups -------------------------------------------------------------------------

def why_cannot_add(actor, user):
    """'' when `actor` may bring `user` into a group: the same test as messaging them directly."""
    return _reach_problem(actor, user, replied=bool(
        (c := Conversation.between(actor, user)) and c.messages.filter(sender=user).exists()))


def _system(conversation, actor, text):
    return _post(actor, conversation, text, kind=Message.SYSTEM)


def create_group(creator, people, title='', body='', attachment=None):
    """A new group with `people` (two or more, besides the creator). Returns the Conversation."""
    problem = _sender_problem(creator)
    if problem:
        raise NetworkError(problem)
    people = list({p.pk: p for p in people if p.pk != creator.pk}.values())
    if len(people) < 2:
        raise NetworkError('Choose at least two people for a group, or message one person directly.')
    if len(people) + 1 > Conversation.MAX_GROUP_SIZE:
        raise NetworkError(f'Groups can have up to {Conversation.MAX_GROUP_SIZE} people.')
    for person in people:
        problem = why_cannot_add(creator, person)
        if problem:
            raise NetworkError(problem)
    body = (body or '').strip()
    if body or attachment is not None:
        _check_body(body, attachment)
    limits, since = _within_message_limit(creator)
    _within_new_conversation_limit(creator, limits, since)

    now = timezone.now()
    with transaction.atomic():
        conversation = Conversation.objects.create(is_group=True, title=(title or '').strip()[:100], created_by=creator)
        Participant.objects.bulk_create(
            [Participant(conversation=conversation, user=creator, is_admin=True, joined_at=now, last_read_at=now)]
            + [Participant(conversation=conversation, user=p, joined_at=now) for p in people])
    _system(conversation, creator, f'{_name(creator)} started the group')
    if body or attachment is not None:
        _post(creator, conversation, body, attachment)
    return conversation


def _require_group_member(actor, conversation):
    if not conversation.is_group:
        raise NetworkError('That only applies to group conversations.')
    if not conversation.is_active_member(actor):
        raise NetworkError('You are no longer in this group.')


def add_people(actor, conversation, people):
    _require_group_member(actor, conversation)
    problem = _sender_problem(actor)
    if problem:
        raise NetworkError(problem)
    current = {u.pk for u in conversation.active_users()}
    new = [p for p in {p.pk: p for p in people}.values() if p.pk not in current]
    if not new:
        raise NetworkError('Everyone you chose is already in the group.')
    if len(current) + len(new) > Conversation.MAX_GROUP_SIZE:
        raise NetworkError(f'Groups can have up to {Conversation.MAX_GROUP_SIZE} people.')
    for person in new:
        problem = why_cannot_add(actor, person)
        if problem:
            raise NetworkError(problem)
    now = timezone.now()
    for person in new:
        # Someone added (or added back) sees the conversation from now on, not what came before.
        Participant.objects.update_or_create(conversation=conversation, user=person, defaults={
            'joined_at': now, 'left_at': None, 'cleared_at': now, 'archived': False, 'is_admin': False,
            'last_read_at': None, 'emailed_at': None})
    names = ', '.join(_name(p) for p in new)
    _system(conversation, actor, f'{_name(actor)} added {names}')


def remove_person(actor, conversation, person):
    _require_group_member(actor, conversation)
    if not Participant.objects.filter(conversation=conversation, user=actor, is_admin=True).exists():
        raise NetworkError('Only the group’s admins can remove people.')
    if person.pk == actor.pk:
        return leave(actor, conversation)
    if not conversation.is_active_member(person):
        raise NetworkError(f'{_name(person)} is not in the group.')
    Participant.objects.filter(conversation=conversation, user=person).update(
        left_at=timezone.now(), is_admin=False, typing_until=None)
    _system(conversation, actor, f'{_name(actor)} removed {_name(person)}')


def leave(user, conversation):
    _require_group_member(user, conversation)
    Participant.objects.filter(conversation=conversation, user=user).update(
        left_at=timezone.now(), is_admin=False, typing_until=None, last_read_at=timezone.now())
    _system(conversation, user, f'{_name(user)} left the group')
    remaining = Participant.objects.filter(conversation=conversation, left_at__isnull=True)
    if remaining.exists() and not remaining.filter(is_admin=True).exists():
        heir = remaining.order_by('joined_at', 'pk').first()
        Participant.objects.filter(pk=heir.pk).update(is_admin=True)


def rename(actor, conversation, title):
    _require_group_member(actor, conversation)
    title = (title or '').strip()[:100]
    if title == conversation.title:
        return
    Conversation.objects.filter(pk=conversation.pk).update(title=title)
    conversation.title = title
    _system(conversation, actor, f'{_name(actor)} named the group “{title}”' if title
            else f'{_name(actor)} removed the group name')


def title_for(conversation, user):
    """What the conversation is called for `user`: the other person, or the group's name or members."""
    if not conversation.is_group:
        return _name(conversation.other(user))
    if conversation.title:
        return conversation.title
    others = [u for u in conversation.active_users() if u.pk != user.pk]
    names = [u.first_name or _name(u) for u in others]
    if len(names) > 3:
        return ', '.join(names[:3]) + f' and {len(names) - 3} more'
    return ', '.join(names) or 'Group'


# --- typing ---------------------------------------------------------------------------

def typing(user, conversation):
    """The composer calls this every few seconds while the person types."""
    if conversation.is_active_member(user):
        Participant.objects.filter(conversation=conversation, user=user).update(
            typing_until=timezone.now() + TYPING_LEASE)


def typing_names(conversation, user):
    return [
        state.user.first_name or _name(state.user)
        for state in Participant.objects.filter(conversation=conversation, typing_until__gt=timezone.now(),
                                                left_at__isnull=True).exclude(user=user).select_related('user')
    ]


# --- reading -------------------------------------------------------------------------

def mark_read(conversation, user):
    Participant.objects.filter(conversation=conversation, user=user, left_at__isnull=True).update(
        last_read_at=timezone.now())


def visible_messages(conversation, user):
    state = _state(conversation, user)
    messages = conversation.messages.select_related('sender', 'sender__profile')
    if state.cleared_at:
        messages = messages.filter(created_at__gt=state.cleared_at)
    if state.left_at:
        messages = messages.filter(created_at__lte=state.left_at)
    return messages


def readers(conversation, user):
    """When each other person in the conversation last read it (for "Seen")."""
    return [
        {'name': state.user.first_name or _name(state.user), 'readAt': state.last_read_at}
        for state in Participant.objects.filter(conversation=conversation, left_at__isnull=True,
                                                last_read_at__isnull=False).exclude(user=user).select_related('user')
    ]


def inbox(user, archived=False):
    """The user's conversation states with something to show, newest first."""
    states = (
        Participant.objects.filter(user=user, archived=archived, conversation__last_message_at__isnull=False)
        .filter(models.Q(cleared_at__isnull=True) | models.Q(conversation__last_message_at__gt=models.F('cleared_at')))
        .select_related('conversation', 'conversation__user_a__profile', 'conversation__user_b__profile',
                        'conversation__last_sender')
        .order_by('-conversation__last_message_at')
    )
    return list(states)


def is_unread(state, user):
    conversation = state.conversation
    return bool(
        state.left_at is None and conversation.last_message_at and conversation.last_sender_id
        and conversation.last_sender_id != user.pk
        and (state.last_read_at is None or conversation.last_message_at > state.last_read_at)
    )


def unread_conversations(user):
    """How many conversations have a message the user has not read — for the nav badge."""
    if not user.is_authenticated:
        return 0
    return (
        Participant.objects.filter(user=user, left_at__isnull=True, conversation__last_message_at__isnull=False)
        .exclude(conversation__last_sender=user)
        .filter(models.Q(last_read_at__isnull=True)
                | models.Q(conversation__last_message_at__gt=models.F('last_read_at')))
        .filter(models.Q(cleared_at__isnull=True) | models.Q(conversation__last_message_at__gt=models.F('cleared_at')))
        .count()
    )


def last_preview(conversation, user):
    message = visible_messages(conversation, user).order_by('-created_at', '-pk').first()
    if message is None:
        return ''
    if message.is_deleted:
        text = 'Message deleted'
    else:
        text = message.body or f'📎 {message.attachment_name}'
    if message.kind == Message.SYSTEM:
        return text[:120]
    if message.sender_id == user.pk:
        who = 'You: '
    elif conversation.is_group:
        who = f'{message.sender.first_name or _name(message.sender)}: '
    else:
        who = ''
    return who + text[:120]


# --- managing -----------------------------------------------------------------------

def set_archived(conversation, user, archived):
    Participant.objects.filter(conversation=conversation, user=user).update(archived=archived)


def clear(conversation, user):
    """Delete the conversation for this person only. The others keep their copy."""
    Participant.objects.filter(conversation=conversation, user=user).update(
        cleared_at=timezone.now(), archived=False, last_read_at=timezone.now())


def unsend(user, message):
    if message.sender_id != user.pk or message.kind != Message.TEXT:
        raise NetworkError('You can only delete your own messages.')
    if timezone.now() - message.created_at > UNSEND_WINDOW:
        raise NetworkError('Messages can be deleted for everyone within an hour of sending.')
    if message.reports.exists():
        # Reported: hidden from everyone in the conversation, but kept for the moderators.
        Message.objects.filter(pk=message.pk).update(deleted_at=timezone.now())
        return
    if message.attachment:
        message.attachment.delete(save=False)
    Message.objects.filter(pk=message.pk).update(deleted_at=timezone.now(), body='', attachment='', attachment_name='')


def block(user, other):
    if other.pk == user.pk:
        raise NetworkError('You cannot block yourself.')
    Block.objects.get_or_create(blocker=user, blocked=other)


def unblock(user, other):
    Block.objects.filter(blocker=user, blocked=other).delete()


def report_message(reporter, message, reason, details=''):
    if message.sender_id == reporter.pk or message.kind != Message.TEXT:
        raise NetworkError('You cannot report this message.')
    if not message.conversation.includes(reporter):
        raise NetworkError('You cannot report this message.')
    limits = NetworkSettings.load()
    services._within_daily_limit(Report.objects.filter(reporter=reporter), limits.daily_reports, 'reports')
    return Report.objects.filter(reporter=reporter, message=message, status=Report.OPEN).first() or Report.objects.create(
        reporter=reporter, message=message, reason=reason, details=(details or '').strip())


def find_people(user, query, limit=8):
    """Members `user` could message, by name, for the "new message" picker."""
    query = (query or '').strip()
    if len(query) < 2:
        return []
    profiles = Profile.objects.filter(is_published=True, is_suspended=False, user__is_active=True).exclude(user=user)
    for word in query.split()[:3]:
        profiles = profiles.filter(models.Q(user__first_name__icontains=word) | models.Q(user__last_name__icontains=word))
    blocked = set(Block.objects.filter(blocker=user).values_list('blocked_id', flat=True)) | set(
        Block.objects.filter(blocked=user).values_list('blocker_id', flat=True))
    return [p for p in profiles.select_related('user')[:limit * 2] if p.user_id not in blocked][:limit]


def attachment_type(message):
    extension = os.path.splitext(message.attachment_name or message.attachment.name)[1].lower()
    return ATTACHMENT_TYPES.get(extension) or mimetypes.guess_type(message.attachment.name)[0] or 'application/octet-stream'


def is_image(message):
    return os.path.splitext(message.attachment_name or '')[1].lower() in IMAGE_EXTENSIONS
