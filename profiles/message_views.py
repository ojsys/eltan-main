"""eProfiles messaging pages (React: Profiles/Messages).

One page shows the inbox and, when one is open, a conversation beside it —
direct or group. The page asks `updates` for new messages, who is typing and a
fresh inbox: every second or two while someone is chatting, less often when
they are idle (see messaging's module docstring for why there is no push).
"""

from django.contrib import messages as flash
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from frontend.inertia import PropsEncoder, render_page
from membership.access import has_member_access

from . import messaging
from . import props as P
from .models import Block, Conversation, Message, Participant, Profile, Report
from .services import NetworkError


def _wants_json(request):
    return request.headers.get('Accept', '').startswith('application/json')


def _person(user):
    profile = getattr(user, 'profile', None)
    if profile is not None and profile.username:
        data = P.person(profile)
        if not profile.is_visible:
            data['url'] = None
        return data
    name = user.get_full_name() or 'ELTAN member'
    return {'username': None, 'name': name, 'headline': '', 'photo': None, 'url': None,
            'initials': ''.join(part[0] for part in name.split()[:2]).upper()}


def _conversation_or_404(request, pk):
    conversation = get_object_or_404(Conversation.objects.select_related('user_a', 'user_b'), pk=pk)
    if not conversation.includes(request.user):
        raise Http404('No such conversation.')
    return conversation


def _faces(conversation, user):
    """The avatars to show for a conversation: the other person, or up to two group members."""
    if not conversation.is_group:
        return [_person(conversation.other(user))]
    return [_person(u) for u in conversation.active_users() if u.pk != user.pk][:2]


def _summary(state, user):
    conversation = state.conversation
    return {
        'id': conversation.pk,
        'url': reverse('profiles:conversation', args=[conversation.pk]),
        'isGroup': conversation.is_group,
        'title': messaging.title_for(conversation, user),
        'faces': _faces(conversation, user),
        'preview': messaging.last_preview(conversation, user),
        'at': conversation.last_message_at,
        'unread': messaging.is_unread(state, user),
        'archived': state.archived,
        'left': state.left_at is not None,
    }


def _message(message, user):
    mine = message.sender_id == user.pk
    system = message.kind == Message.SYSTEM
    attachment = None
    if message.attachment and not message.is_deleted:
        attachment = {
            'name': message.attachment_name,
            'url': reverse('profiles:message_file', args=[message.pk]),
            'image': messaging.is_image(message),
        }
    return {
        'id': message.pk,
        'system': system,
        'mine': mine and not system,
        'sender': None if mine or system else _person(message.sender),
        'body': '' if message.is_deleted else message.body,
        'deleted': message.is_deleted,
        'at': message.created_at,
        'attachment': attachment,
        'canUnsend': mine and not system and not message.is_deleted
        and timezone.now() - message.created_at <= messaging.UNSEND_WINDOW,
        'unsendUrl': reverse('profiles:unsend_message', args=[message.pk]) if mine and not system else None,
        'reportUrl': reverse('profiles:report_message', args=[message.pk]) if not mine and not system else None,
    }


def _thread(conversation, user):
    state = messaging._state(conversation, user)
    reason = messaging.why_cannot_post(user, conversation)
    urls = {
        'send': reverse('profiles:conversation', args=[conversation.pk]),
        'typing': reverse('profiles:typing', args=[conversation.pk]),
        'archive': reverse('profiles:archive_conversation', args=[conversation.pk]),
        'clear': reverse('profiles:clear_conversation', args=[conversation.pk]),
    }
    data = {
        'id': conversation.pk,
        'isGroup': conversation.is_group,
        'title': messaging.title_for(conversation, user),
        'messages': [_message(m, user) for m in messaging.visible_messages(conversation, user)],
        'readers': messaging.readers(conversation, user),
        'typing': messaging.typing_names(conversation, user),
        'canSend': not reason,
        'cannotSendReason': reason,
        'archived': state.archived,
        'urls': urls,
    }
    if conversation.is_group:
        admins = set(Participant.objects.filter(conversation=conversation, is_admin=True, left_at__isnull=True)
                     .values_list('user_id', flat=True))
        me_admin = user.pk in admins
        active = state.left_at is None
        data.update({
            'other': None,
            'groupName': conversation.title,
            'left': not active,
            'meIsAdmin': me_admin,
            'members': [{
                **_person(u), 'id': u.pk, 'isAdmin': u.pk in admins, 'isMe': u.pk == user.pk,
                'removeUrl': reverse('profiles:group_remove', args=[conversation.pk, u.pk])
                if me_admin and active and u.pk != user.pk else None,
            } for u in conversation.active_users()],
        })
        if active:
            urls.update({
                'rename': reverse('profiles:group_rename', args=[conversation.pk]),
                'add': reverse('profiles:group_add', args=[conversation.pk]),
                'leave': reverse('profiles:group_leave', args=[conversation.pk]),
            })
    else:
        other = conversation.other(user)
        data.update({
            'other': _person(other),
            'blockedByMe': Block.objects.filter(blocker=user, blocked=other).exists(),
        })
        urls['block'] = (reverse('profiles:block', args=[other.profile.username])
                         if getattr(other, 'profile', None) and other.profile.username else None)
    return data


def _page(request, *, thread=None, draft=None):
    archived = request.GET.get('archived') == '1'
    states = messaging.inbox(request.user, archived=archived)
    return render_page(request, 'Profiles/Messages', {
        'conversations': [_summary(state, request.user) for state in states],
        'showingArchived': archived,
        'thread': thread,
        'draft': draft,
        'canStart': has_member_access(request.user),
        'maxGroupSize': Conversation.MAX_GROUP_SIZE,
        'reportReasons': [{'value': value, 'label': label} for value, label in Report.REASON_CHOICES],
        'urls': {'inbox': reverse('profiles:messages'), 'updates': reverse('profiles:message_updates'),
                 'settings': reverse('profiles:privacy'), 'people': reverse('profiles:message_people'),
                 'newGroup': reverse('profiles:new_group')},
    }, title='Messages', noindex=True)


@login_required
def inbox(request):
    return _page(request)


@login_required
def conversation(request, pk):
    convo = _conversation_or_404(request, pk)
    if request.method == 'POST':
        return _respond_to_send(request, lambda: messaging.post(
            request.user, convo, request.POST.get('body', ''), request.FILES.get('attachment')),
            reverse('profiles:conversation', args=[pk]))
    messaging.mark_read(convo, request.user)
    return _page(request, thread=_thread(convo, request.user))


@login_required
def compose(request, username):
    """A new direct conversation. If there is one already, that is where they go."""
    profile = get_object_or_404(Profile.objects.select_related('user'), username=username)
    other = profile.user
    existing = Conversation.between(request.user, other)
    if request.method == 'POST':
        return _respond_to_send(request, lambda: messaging.send(
            request.user, other, request.POST.get('body', ''), request.FILES.get('attachment')))
    if existing and existing.messages.exists():
        return redirect('profiles:conversation', pk=existing.pk)
    reason = messaging.why_cannot_send(request.user, other, existing)
    return _page(request, draft={
        'to': _person(other), 'canSend': not reason, 'cannotSendReason': reason,
        'sendUrl': reverse('profiles:compose', args=[username]),
    })


def _respond_to_send(request, action, redirect_to=None):
    try:
        message = action()
    except NetworkError as exc:
        if _wants_json(request):
            return JsonResponse({'error': str(exc)}, status=400)
        flash.error(request, str(exc))
        return redirect(redirect_to or reverse('profiles:messages'))
    url = reverse('profiles:conversation', args=[message.conversation_id])
    if _wants_json(request):
        return JsonResponse({'message': _message(message, request.user), 'conversationUrl': url}, encoder=PropsEncoder)
    return redirect(url)


@login_required
def updates(request):
    """What changed: the unread count, the inbox, and in the open conversation anything after `after`.

    `light=1` asks only for the unread count: every page's header uses it.
    """
    data = {'unread': messaging.unread_conversations(request.user)}
    if request.GET.get('light') == '1':
        return JsonResponse(data)
    data['conversations'] = [_summary(s, request.user) for s in
                             messaging.inbox(request.user, archived=request.GET.get('archived') == '1')]
    pk = request.GET.get('conversation')
    if pk and pk.isdigit():
        convo = _conversation_or_404(request, int(pk))
        if request.GET.get('visible') == '1':
            messaging.mark_read(convo, request.user)
        after = int(request.GET.get('after') or 0)
        thread = _thread(convo, request.user)
        data['thread'] = {
            'messages': [m for m in thread['messages'] if m['id'] > after],
            # Ids still on show, so a message someone unsent disappears here too.
            'deletedIds': [m['id'] for m in thread['messages'] if m['deleted']],
            'readers': thread['readers'], 'typing': thread['typing'],
            'canSend': thread['canSend'], 'cannotSendReason': thread['cannotSendReason'],
            'title': thread['title'], 'members': thread.get('members'),
        }
    return JsonResponse(data, encoder=PropsEncoder)


@login_required
@require_POST
def typing(request, pk):
    messaging.typing(request.user, _conversation_or_404(request, pk))
    return JsonResponse({'ok': True})


@login_required
def people(request):
    """The "new message" picker: members the viewer could write to, by name."""
    if not has_member_access(request.user):
        return JsonResponse({'people': []})
    found = messaging.find_people(request.user, request.GET.get('q', ''))
    return JsonResponse({'people': [{**_person(p.user), 'id': p.user_id} for p in found]})


def _users_from(request):
    from account.models import CustomUser

    ids = [int(i) for i in request.POST.getlist('people') if str(i).isdigit()][:Conversation.MAX_GROUP_SIZE]
    return list(CustomUser.objects.filter(pk__in=ids, is_active=True).select_related('profile'))


@login_required
@require_POST
def new_group(request):
    try:
        convo = messaging.create_group(request.user, _users_from(request), request.POST.get('title', ''),
                                       request.POST.get('body', ''), request.FILES.get('attachment'))
    except NetworkError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    return JsonResponse({'conversationUrl': reverse('profiles:conversation', args=[convo.pk])})


def _group_action(request, pk, action, done):
    convo = _conversation_or_404(request, pk)
    try:
        action(convo)
    except NetworkError as exc:
        flash.error(request, str(exc))
    else:
        if done:
            flash.success(request, done)
    return convo


@login_required
@require_POST
def group_add(request, pk):
    convo = _group_action(request, pk, lambda c: messaging.add_people(request.user, c, _users_from(request)), '')
    if _wants_json(request):
        return JsonResponse({'ok': True})
    return redirect('profiles:conversation', pk=convo.pk)


@login_required
@require_POST
def group_rename(request, pk):
    convo = _group_action(request, pk, lambda c: messaging.rename(request.user, c, request.POST.get('title', '')), '')
    return redirect('profiles:conversation', pk=convo.pk)


@login_required
@require_POST
def group_remove(request, pk, user_id):
    from account.models import CustomUser

    person = get_object_or_404(CustomUser, pk=user_id)
    convo = _group_action(request, pk, lambda c: messaging.remove_person(request.user, c, person), '')
    return redirect('profiles:conversation', pk=convo.pk)


@login_required
@require_POST
def group_leave(request, pk):
    _group_action(request, pk, lambda c: messaging.leave(request.user, c),
                  'You left the group. You keep what was said while you were in it.')
    return redirect('profiles:messages')


@login_required
@require_POST
def archive(request, pk):
    convo = _conversation_or_404(request, pk)
    archived = request.POST.get('archived', '1') == '1'
    messaging.set_archived(convo, request.user, archived)
    flash.success(request, 'Conversation archived.' if archived else 'Conversation moved to your inbox.')
    return redirect('profiles:messages')


@login_required
@require_POST
def clear(request, pk):
    convo = _conversation_or_404(request, pk)
    messaging.clear(convo, request.user)
    flash.success(request, 'Conversation deleted for you. Everyone else keeps their copy.')
    return redirect('profiles:messages')


@login_required
@require_POST
def unsend(request, pk):
    message = get_object_or_404(Message.objects.select_related('conversation'), pk=pk)
    if not message.conversation.includes(request.user):
        raise Http404()
    try:
        messaging.unsend(request.user, message)
    except NetworkError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    return JsonResponse({'ok': True})


@login_required
@require_POST
def report_message(request, pk):
    message = get_object_or_404(Message.objects.select_related('conversation'), pk=pk)
    if not message.conversation.includes(request.user):
        raise Http404()
    reason = request.POST.get('reason', '')
    if reason not in dict(Report.REASON_CHOICES):
        return JsonResponse({'error': 'Choose a reason.'}, status=400)
    try:
        messaging.report_message(request.user, message, reason, request.POST.get('details', ''))
    except NetworkError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    return JsonResponse({'ok': True})


@login_required
def message_file(request, pk):
    """An attachment, for the people in the conversation only (and only what they can see)."""
    message = get_object_or_404(Message.objects.select_related('conversation'), pk=pk)
    if (not message.conversation.includes(request.user) or message.is_deleted or not message.attachment
            or not messaging.visible_messages(message.conversation, request.user).filter(pk=message.pk).exists()):
        raise Http404()
    inline = messaging.is_image(message)
    response = FileResponse(message.attachment.open('rb'), content_type=messaging.attachment_type(message),
                            as_attachment=not inline, filename=message.attachment_name)
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, max-age=3600'
    return response


@login_required
@require_POST
def block(request, username):
    other = get_object_or_404(Profile, username=username).user
    if request.POST.get('unblock') == '1':
        messaging.unblock(request.user, other)
        flash.success(request, 'Unblocked. You can message each other again.')
    else:
        try:
            messaging.block(request.user, other)
        except NetworkError as exc:
            flash.error(request, str(exc))
        else:
            flash.success(request, 'Blocked. Neither of you can message the other. They are not told.')
    back = request.POST.get('next') or reverse('profiles:messages')
    return redirect(back if back.startswith('/') and not back.startswith('//') else reverse('profiles:messages'))
