"""Props every React page receives: who is signed in, the site's settings, flash messages."""
from django.urls import reverse

from .inertia import csrf, flash


def _site():
    from core.models import SiteSettings
    from core.models_cms import SocialLink

    settings = SiteSettings.objects.first()
    links = [{'platform': link.platform, 'url': link.url}
             for link in SocialLink.objects.filter(is_active=True).order_by('order')]
    if not links:
        links = [
            {'platform': 'facebook', 'url': 'https://web.facebook.com/eltanigeria'},
            {'platform': 'youtube', 'url': 'https://www.youtube.com/@eltanigeria'},
            {'platform': 'telegram', 'url': 'https://t.me/+eL42B0Gbv2UwMjI0'},
        ]
    return {
        'name': (settings and settings.site_name) or 'ELTAN',
        'longName': 'English Language Teachers Association of Nigeria',
        'description': (settings and settings.site_description)
        or 'English Language Teachers Association of Nigeria. Advancing English language teaching nationwide.',
        'logo': settings.logo.url if settings and settings.logo else None,
        'email': (settings and settings.contact_email) or 'info@eltanigeria.org',
        'phone': (settings and settings.contact_phone) or '+234 706 077 7753',
        'socials': links,
    }


def _user(request):
    user = request.user
    if not user.is_authenticated:
        return None
    from membership.access import has_member_access
    from profiles.messaging import unread_conversations
    from profiles.services import unread_count

    name = user.get_full_name() or user.email
    profile = getattr(user, 'profile', None) if hasattr(user, 'profile') else None
    try:
        photo = profile.photo.url if profile and profile.photo else None
    except ValueError:
        photo = None
    initials = ''.join(part[0] for part in (user.first_name, user.last_name) if part).upper() or name[:1].upper()
    return {
        'name': name,
        'firstName': user.first_name,
        'email': user.email,
        'initials': initials,
        'photo': photo,
        'isStaff': user.is_staff,
        'isMember': has_member_access(user),
        'unread': unread_count(user),
        'unreadMessages': unread_conversations(user),
    }


def shared(request):
    return {
        'auth': {'user': _user(request)},
        'site': _site,
        'flash': flash(request),
        'csrfToken': csrf(request),
        'urls': {
            'logout': reverse('logout'),
        },
    }
