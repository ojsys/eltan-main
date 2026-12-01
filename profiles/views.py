from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from portfolio.sources import eltan_certificates

from . import services
from .forms import (
    DeletionRequestForm,
    DirectoryFilterForm,
    ExperienceFormSet,
    ProfileForm,
    QualificationFormSet,
    ReportForm,
    UpdateForm,
)
from .models import (
    PRIVATE,
    PUBLIC,
    VIEWER_MEMBER,
    VIEWER_OWNER,
    Connection,
    DeletionRequest,
    Notification,
    Profile,
    Update,
)

PHOTO_SIZE = 600
COVER_SIZE = 1600


def _visible_to(level):
    """Visibility values a viewer at `level` may see."""
    if level >= VIEWER_OWNER:
        return [PUBLIC, 'members', PRIVATE]
    if level >= VIEWER_MEMBER:
        return [PUBLIC, 'members']
    return [PUBLIC]


# --- the directory (PR-5) ---------------------------------------------------------

def directory(request):
    form = DirectoryFilterForm(request.GET or None)
    level = services.viewer_level(request.user)
    allowed = _visible_to(level)
    profiles = (
        Profile.objects.filter(is_published=True, is_suspended=False, user__is_active=True)
        .select_related('user').order_by('user__first_name', 'user__last_name')
    )
    if form.is_valid():
        data = form.cleaned_data
        # A field can only be searched where this viewer could see it, or a
        # search would reveal what the member chose to hide.
        if data['q']:
            q = data['q'].strip()
            name = Q()
            for word in q.split():
                name &= Q(user__first_name__icontains=word) | Q(user__last_name__icontains=word)
            profiles = profiles.filter(
                name
                | Q(headline__icontains=q)
                | Q(institution__icontains=q, institution_visibility__in=allowed)
                | Q(specializations__icontains=q, specializations_visibility__in=allowed)
            )
        if data['state']:
            profiles = profiles.filter(state=data['state'], state_visibility__in=allowed)
        if data['level']:
            profiles = profiles.filter(teaching_levels__contains=data['level'], teaching_visibility__in=allowed)
        if data['specialization']:
            profiles = profiles.filter(
                specializations__icontains=data['specialization'].strip(), specializations_visibility__in=allowed,
            )

    page = Paginator(profiles, 24).get_page(request.GET.get('page'))
    query = request.GET.copy()
    query.pop('page', None)
    return render(request, 'profiles/directory.html', {
        'form': form, 'page': page, 'level': level, 'query': query.urlencode(),
        'my_profile': Profile.objects.filter(user=request.user).first() if request.user.is_authenticated else None,
    })


# --- a profile (PR-3) ---------------------------------------------------------------

def detail(request, username):
    profile = get_object_or_404(Profile.objects.select_related('user'), username=username)
    level = services.viewer_level(request.user, profile)
    is_owner = level == VIEWER_OWNER
    if not profile.is_visible and not (is_owner or request.user.is_staff):
        raise Http404('No such profile.')

    show = profile.visible_sections(level)
    connection = None
    if request.user.is_authenticated and not is_owner:
        connection = Connection.between(request.user, profile.user)

    updates = []
    if show['updates']:
        updates = Update.shown().filter(author=profile.user)[:10] if profile.is_visible else (
            Update.objects.filter(author=profile.user, is_hidden=False)[:10]
        )

    connections = []
    if show['connections']:
        ids = Connection.connected_user_ids(profile.user)
        connections = list(
            Profile.objects.filter(user_id__in=ids, is_published=True, is_suspended=False)
            .select_related('user')[:12]
        )

    percent, missing = profile.completeness() if is_owner else (None, [])
    share_url = request.build_absolute_uri(profile.get_absolute_url())
    return render(request, 'profiles/profile.html', {
        'profile': profile,
        'show': show,
        'is_owner': is_owner,
        'connection': connection,
        'connection_count': services.connection_count(profile.user),
        'connections': connections,
        'certificates': eltan_certificates(profile.user) if show['certificates'] else [],
        'qualifications': profile.qualifications.all() if show['qualifications'] else [],
        'experiences': profile.experiences.all() if show['experience'] else [],
        'updates': updates,
        'completeness': percent,
        'missing': missing,
        'share_url': share_url,
        'can_publish': services.can_publish(profile.user) if is_owner else (True, ''),
    })


@login_required
def my_profile(request):
    return redirect(Profile.for_user(request.user).get_absolute_url())


@login_required
def edit(request):
    profile = Profile.for_user(request.user)
    form = ProfileForm(request.POST or None, request.FILES or None, instance=profile)
    qualifications = QualificationFormSet(request.POST or None, instance=profile, prefix='qualifications')
    experiences = ExperienceFormSet(request.POST or None, instance=profile, prefix='experiences')

    if request.method == 'POST' and form.is_valid() and qualifications.is_valid() and experiences.is_valid():
        with transaction.atomic():
            profile = form.save(commit=False)
            for field, size in (('photo', PHOTO_SIZE), ('cover', COVER_SIZE)):
                upload = form.cleaned_data.get(field)
                if field in form.changed_data and upload and hasattr(upload, 'size'):
                    getattr(profile, field).save(*services.shrink_image(upload, size), save=False)
            profile.save()
            qualifications.save()
            experiences.save()
        messages.success(request, 'Your profile has been saved.')
        return redirect(profile.get_absolute_url())

    percent, missing = profile.completeness()
    return render(request, 'profiles/edit.html', {
        'profile': profile, 'form': form, 'qualifications': qualifications, 'experiences': experiences,
        'completeness': percent, 'missing': missing,
    })


@login_required
@require_POST
def set_published(request):
    profile = Profile.for_user(request.user)
    if request.POST.get('publish') == '1':
        try:
            services.publish(profile)
        except services.NetworkError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, 'Your profile is published. It now appears in the member directory.')
    else:
        services.unpublish(profile)
        messages.success(request, 'Your profile is unpublished. Only you can see it now.')
    return redirect(profile.get_absolute_url())


@login_required
def privacy(request):
    """Unpublish, and the request to delete the account altogether."""
    profile = Profile.for_user(request.user)
    form = DeletionRequestForm(request.POST or None)
    pending = DeletionRequest.objects.filter(user=request.user, completed_at__isnull=True).first()
    if request.method == 'POST' and form.is_valid() and not pending:
        DeletionRequest.objects.create(
            user=request.user, email=request.user.email, reason=form.cleaned_data['reason'],
        )
        services.unpublish(profile)
        messages.success(
            request,
            'Your request has been sent. ELTAN will delete your account and confirm by email. '
            'Your profile has been unpublished in the meantime.',
        )
        return redirect('profiles:privacy')
    return render(request, 'profiles/privacy.html', {'profile': profile, 'form': form, 'pending': pending})


# --- connections (PR-6) ------------------------------------------------------------

@login_required
def connections(request):
    user = request.user
    accepted_ids = Connection.connected_user_ids(user)
    return render(request, 'profiles/connections.html', {
        'incoming': Connection.objects.filter(recipient=user, status=Connection.PENDING)
                                      .select_related('requester__profile'),
        'outgoing': Connection.objects.filter(requester=user, status=Connection.PENDING)
                                      .select_related('recipient__profile'),
        'connected': Profile.objects.filter(user_id__in=accepted_ids).select_related('user'),
        'my_profile': Profile.objects.filter(user=user).first(),
    })


@login_required
@require_POST
def connect(request, username):
    profile = get_object_or_404(Profile, username=username)
    try:
        connection = services.request_connection(request.user, profile)
    except services.NetworkError as exc:
        messages.error(request, str(exc))
    else:
        if connection and connection.status == Connection.ACCEPTED:
            messages.success(request, f'You are connected with {profile.full_name}.')
        else:
            messages.success(request, f'Connection request sent to {profile.full_name}.')
    return redirect(request.POST.get('next') or profile.get_absolute_url())


@login_required
@require_POST
def respond(request, pk):
    connection = get_object_or_404(Connection, pk=pk, recipient=request.user)
    accept = request.POST.get('accept') == '1'
    try:
        services.respond(connection, request.user, accept=accept)
    except services.NetworkError as exc:
        messages.error(request, str(exc))
    else:
        name = f'{connection.requester.first_name} {connection.requester.last_name}'.strip()
        messages.success(request, f'You are now connected with {name}.' if accept else 'Request declined.')
    return redirect('profiles:connections')


@login_required
@require_POST
def disconnect(request, username):
    profile = get_object_or_404(Profile, username=username)
    if services.remove_connection(request.user, profile.user):
        messages.success(request, 'Done.')
    return redirect(request.POST.get('next') or profile.get_absolute_url())


# --- updates and the feed (PR-8) -----------------------------------------------------

@login_required
def feed(request):
    form = UpdateForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        try:
            update = services.post_update(
                request.user, form.cleaned_data['text'], form.cleaned_data.get('image'),
                form.cleaned_data.get('link') or '',
            )
        except services.NetworkError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(
                request, 'Posted.' if update.is_approved
                else 'Thank you — your update will appear once an admin has approved it.',
            )
            return redirect('profiles:feed')
    page = Paginator(services.feed_for(request.user), 20).get_page(request.GET.get('page'))
    my_profile = Profile.objects.filter(user=request.user).first()
    return render(request, 'profiles/feed.html', {
        'form': form, 'page': page, 'my_profile': my_profile,
        'has_connections': bool(Connection.connected_user_ids(request.user)),
    })


@login_required
@require_POST
def delete_update(request, pk):
    update = get_object_or_404(Update, pk=pk, author=request.user)
    update.delete()
    messages.success(request, 'Your update has been deleted.')
    return redirect(request.POST.get('next') or 'profiles:feed')


# --- reports (PR-11) ---------------------------------------------------------------

@login_required
def report(request, kind, pk):
    if kind == 'profile':
        target = get_object_or_404(Profile, pk=pk)
        back = target.get_absolute_url()
        target_kwargs = {'profile': target}
    elif kind == 'update':
        target = get_object_or_404(Update, pk=pk)
        back = request.GET.get('next') or 'profiles:feed'
        target_kwargs = {'update': target}
    else:
        raise Http404()

    form = ReportForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            services.report(request.user, reason=form.cleaned_data['reason'],
                            details=form.cleaned_data['details'], **target_kwargs)
        except services.NetworkError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, 'Thank you. An ELTAN admin will review your report.')
        return redirect(request.POST.get('next') or back)
    return render(request, 'profiles/report.html', {
        'form': form, 'kind': kind, 'target': target, 'next': request.GET.get('next', ''),
    })


# --- notifications (PR-10) ------------------------------------------------------------

@login_required
def notifications(request):
    items = list(Notification.objects.filter(user=request.user).select_related('actor__profile')[:50])
    Notification.objects.filter(user=request.user, read_at__isnull=True).update(read_at=timezone.now())
    return render(request, 'profiles/notifications.html', {'items': items})
