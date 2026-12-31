"""eProfiles data shaped as props for the React pages.

Only what a viewer may see goes out: person cards carry institution and state
only where the member's visibility settings allow it (see views._card_facts),
and a post's edit/delete rights are worked out here, not in the browser.
"""
from django.urls import reverse

from .models import Reaction

REACTION_KINDS = [{'kind': kind, 'label': label} for kind, label in Reaction.KIND_CHOICES]


def _media(field):
    try:
        return field.url if field else None
    except ValueError:
        return None


def person(profile):
    """The smallest picture of a member: name, headline, photo, link."""
    if profile is None:
        return None
    return {
        'username': profile.username,
        'name': profile.full_name,
        'headline': profile.headline,
        'initials': profile.initials,
        'photo': _media(profile.photo),
        'url': profile.get_absolute_url(),
    }


def card(profile):
    """A member in the directory or "people you may know", with the viewer's connection state."""
    data = person(profile)
    data.update({
        'cover': _media(profile.cover),
        'institution': getattr(profile, 'card_institution', ''),
        'state': getattr(profile, 'card_state', ''),
        'connection': getattr(profile, 'conn_state', None) or '',
        'connectionId': getattr(profile, 'conn_pk', None),
        'isMe': bool(getattr(profile, 'is_me', False)),
    })
    return data


def comment(item, viewer):
    """A comment decorated by services.decorate_comments, with the replies under it."""
    answered = getattr(item.reply_to, 'profile', None) if item.reply_to_id else None
    can_delete = viewer.is_authenticated and viewer.pk in (item.author_id, item.update.author_id)
    return {
        'id': item.pk,
        'author': person(getattr(item.author, 'profile', None)),
        'isPostAuthor': item.author_id == item.update.author_id,
        'text': item.text,
        'parentId': item.parent_id,
        'replyTo': {'name': answered.full_name, 'url': answered.get_absolute_url()}
        if answered and answered.is_visible else None,
        'replies': [comment(reply, viewer) for reply in item.thread],
        'reactions': comment_reactions(item),
        'reactUrl': reverse('profiles:react_comment', args=[item.pk]),
        'reactionsUrl': reverse('profiles:comment_reactions', args=[item.pk]) if viewer.is_authenticated else None,
        'createdAt': item.created_at,
        'canDelete': can_delete,
        'deleteUrl': reverse('profiles:delete_comment', args=[item.pk]) if can_delete else None,
        'reportUrl': reverse('profiles:report', args=['comment', item.pk]) if viewer.is_authenticated and not can_delete else None,
    }


def comment_reactions(item):
    return {'total': item.reaction_total, 'top': item.reaction_top, 'mine': item.my_reaction}


def reaction_summary(update):
    return {
        'total': update.reaction_total,
        'top': [kind for kind, _ in update.reaction_kinds],
        'mine': update.my_reaction,
        'names': update.reaction_names,
    }


def post(update, viewer, request):
    """A post decorated by services.decorate, for the feed and the post page."""
    mine = viewer.is_authenticated and update.author_id == viewer.pk
    return {
        'id': update.pk,
        'author': person(getattr(update.author, 'profile', None)),
        'text': update.text,
        'image': _media(update.image),
        'link': update.link,
        'linkDomain': update.link_domain if update.link else '',
        'createdAt': update.created_at,
        'visibility': update.visibility,
        'approved': update.is_approved,
        'url': update.get_absolute_url(),
        'shareUrl': request.build_absolute_uri(update.get_absolute_url()),
        'reactions': reaction_summary(update),
        'reactionsUrl': reverse('profiles:reactions', args=[update.pk]) if viewer.is_authenticated else None,
        'threadUrl': reverse('profiles:thread', args=[update.pk]),
        'commentTotal': update.comment_total,
        'threadTotal': update.thread_total,
        'comments': [comment(item, viewer) for item in update.recent_comments],
        'isMine': mine,
        'reactUrl': reverse('profiles:react', args=[update.pk]),
        'commentUrl': reverse('profiles:comment', args=[update.pk]),
        'deleteUrl': reverse('profiles:delete_update', args=[update.pk]) if mine else None,
        'reportUrl': reverse('profiles:report', args=['update', update.pk]) if viewer.is_authenticated and not mine else None,
    }


def sidebar(request, context):
    """The left column: the viewer's own card and counts (from views._network_sidebar)."""
    mine = context.get('my_profile')
    if not request.user.is_authenticated:
        return {'me': None}
    return {
        'me': {
            **person(mine),
            'cover': _media(mine.cover),
            'institution': mine.institution,
            'published': mine.is_published,
            'suspended': mine.is_suspended,
        } if mine else None,
        'connectionCount': context.get('connection_count', 0),
        'pendingRequests': context.get('pending_requests', 0),
        'completeness': context.get('completeness', 0),
    }
