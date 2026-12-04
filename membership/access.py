"""Who counts as an ELTAN member, and the gate in front of members-only features.

A member is someone with a paid subscription covering today. Everyone else is
a guest: a visitor, someone with an account who has not subscribed or whose
membership has lapsed, or a webinar registrant with only a name and an email.
Guests can read and browse; taking part is for members.

Staff pass every gate (they run and test these features) but are never treated
as members for anything they would *earn*, like the Yearly Professional
Certificate: `is_current_member` is the strict test, `has_member_access` the gate.
"""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone

# What each members-only feature is called on the page that turns a guest away.
FEATURES = {
    'portfolio': ('CPD portfolio', 'Keep your professional development record, add achievements and produce reports.'),
    'community': ('the eProfiles community', 'Post, comment, react and connect with other English language teachers.'),
    'sigs': ('Special Interest Groups', 'Join groups of members working on the same area of English language teaching.'),
    'search': ('member search', 'Find other ELTAN members by name.'),
    'badges': ('badges', 'Show the badges you earn at ELTAN webinars on your dashboard and eProfile, and share them.'),
}


def is_current_member(user):
    """A paid subscription covering today."""
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    from .models import Subscription

    today = timezone.localdate()
    return Subscription.objects.filter(
        user=user, payment_status='paid', start_date__lte=today, end_date__gte=today,
    ).exists()


def has_member_access(user):
    return bool(user and getattr(user, 'is_authenticated', False) and (user.is_staff or is_current_member(user)))


def members_only_message(feature):
    name = FEATURES[feature][0]
    return f'{name[0].upper()}{name[1:]} {"are" if name.endswith("s") else "is"} for ELTAN members. Subscribe to take part.'


def members_only_page(request, feature, status=403):
    from frontend.inertia import render_page

    name, benefit = FEATURES[feature]
    return render_page(request, 'Member/MembersOnly', {
        'feature': name, 'benefit': benefit,
        'subscribeUrl': reverse('subscribe'),
        'lapsed': _has_lapsed(request.user),
    }, title='For ELTAN members', status=status, noindex=True)


def _has_lapsed(user):
    from .models import Subscription

    return bool(user.is_authenticated and Subscription.objects.filter(user=user, payment_status='paid').exists())


def members_only(feature):
    """Sign-in, then membership. A guest gets a page saying why; a POST or fetch gets told and sent back."""
    def decorator(view):
        @login_required
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if has_member_access(request.user):
                return view(request, *args, **kwargs)
            message = members_only_message(feature)
            if request.headers.get('Accept', '').startswith('application/json') or request.GET.get('partial'):
                return JsonResponse({'error': message, 'membersOnly': True}, status=403)
            if request.method == 'POST':
                from django.contrib import messages
                from django.utils.http import url_has_allowed_host_and_scheme

                messages.info(request, message)
                back = request.POST.get('next') or request.headers.get('Referer') or '/'
                if not url_has_allowed_host_and_scheme(back, {request.get_host()}, request.is_secure()):
                    back = '/'
                return redirect(back)
            return members_only_page(request, feature)
        return wrapped
    return decorator
