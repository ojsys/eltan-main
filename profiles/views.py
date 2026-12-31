from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, F, Q
from django.http import Http404, JsonResponse
from frontend.inertia import PropsEncoder
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from membership.models import Events
from events import badges as event_badges
from membership.access import has_member_access, members_only, members_only_message
from portfolio.sources import eltan_certificates

from . import props as P
from . import services
from frontend.inertia import form_errors, render_page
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
    Comment,
    Connection,
    DeletionRequest,
    Notification,
    Profile,
    Reaction,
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


# --- the eProfiles side column ----------------------------------------------------

def _network_sidebar(request):
    """What the left column of the feed, directory and network pages shows."""
    if not request.user.is_authenticated:
        return {'my_profile': None}
    my_profile = Profile.objects.filter(user=request.user).first()
    percent, _ = my_profile.completeness() if my_profile else (0, [])
    return {
        'my_profile': my_profile,
        'completeness': percent,
        'connection_count': services.connection_count(request.user),
        'pending_requests': Connection.objects.filter(recipient=request.user, status=Connection.PENDING).count(),
    }


def _connection_states(viewer, profiles):
    """For each listed member: connected, sent, received, or nothing. Keyed by user id."""
    if not viewer.is_authenticated:
        return {}
    ids = [profile.user_id for profile in profiles]
    states = {}
    links = Connection.objects.filter(
        Q(requester=viewer, recipient_id__in=ids) | Q(recipient=viewer, requester_id__in=ids),
    ).exclude(status=Connection.DECLINED)
    for link in links:
        other = link.recipient_id if link.requester_id == viewer.pk else link.requester_id
        if link.status == Connection.ACCEPTED:
            states[other] = 'connected'
        else:
            states[other] = 'sent' if link.requester_id == viewer.pk else ('received', link.pk)
    return states


def _card_facts(profiles, level):
    """Institution and state for a person card, only where this viewer may see them."""
    for profile in profiles:
        profile.card_institution = profile.institution if profile.can_see('institution', level) else ''
        profile.card_state = profile.state_label if profile.state and profile.can_see('state', level) else ''
    return profiles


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
    page.object_list = list(page.object_list)      # annotated below, so evaluate once
    _card_facts(page.object_list, level)
    states = _connection_states(request.user, page.object_list)
    for profile in page.object_list:
        state = states.get(profile.user_id)
        profile.conn_state, profile.conn_pk = (state if isinstance(state, tuple) else (state, None))
        profile.is_me = request.user.is_authenticated and profile.user_id == request.user.pk
    filtered = form.is_valid() and any(form.cleaned_data.values())
    side = _network_sidebar(request)
    my_profile = side.get('my_profile')

    def options(field):
        return [{'value': value, 'label': label} for value, label in form.fields[field].choices if value]

    return render_page(request, 'Profiles/Directory', {
        'side': P.sidebar(request, side),
        'people': [P.card(profile) for profile in page.object_list],
        'total': page.paginator.count,
        'pagination': {'page': page.number, 'pages': page.paginator.num_pages},
        'filters': {key: request.GET.get(key, '') for key in ('q', 'state', 'level', 'specialization')},
        'filtered': filtered,
        'states': options('state'),
        'levels': options('level'),
        'canConnect': bool(my_profile and my_profile.is_published),
    }, title='Find colleagues',
        description='Find English language teachers and lecturers across Nigeria in ELTAN eProfiles.')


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
    experiences = list(profile.experiences.all()) if show['experience'] else []
    certificates = eltan_certificates(profile.user) if show['certificates'] else []
    badges = event_badges.badges_for(profile.user) if show['certificates'] else []
    first_year = min((item.start_year for item in experiences if item.start_year), default=None)
    can_publish, cannot_publish_reason = services.can_publish(profile.user) if is_owner else (True, '')

    def chip(section):
        """The owner sees who each section is shown to."""
        if not is_owner:
            return None
        return {'value': getattr(profile, f'{section}_visibility'),
                'label': getattr(profile, f'get_{section}_visibility_display')()}

    if connection is None:
        relation = 'none'
    elif connection.status == Connection.ACCEPTED:
        relation = 'connected'
    elif connection.status == Connection.PENDING:
        relation = 'sent' if connection.requester_id == request.user.pk else 'received'
    else:   # declined: say nothing that tells them so
        relation = 'sent' if connection.requester_id == request.user.pk else 'none'

    updates = services.decorate(updates, request.user)
    return render_page(request, 'Profiles/Profile', {
        'profile': {
            **P.person(profile),
            'cover': P._media(profile.cover),
            'institution': profile.institution if show['institution'] else '',
            'state': profile.state_label if show['state'] and profile.state else '',
            'bio': profile.bio if show['bio'] else '',
            'teaching': profile.teaching_level_labels if show['teaching'] else [],
            'specializations': profile.specialization_list if show['specializations'] else [],
            'email': profile.user.email if show['email'] else '',
            'phone': profile.phone if show['phone'] else '',
            'published': profile.is_published,
            'suspended': profile.is_suspended,
            'visible': profile.is_visible,
            'isMember': services.is_current_member(profile.user),
            'shareUrl': share_url,
        },
        'show': show,
        'chips': {key: chip(key) for key in ('bio', 'certificates', 'experience', 'qualifications', 'email', 'phone')},
        'isOwner': is_owner,
        'isStaffView': not is_owner and not profile.is_visible,
        'relation': relation,
        'connectionId': connection.pk if connection else None,
        'connectionCount': services.connection_count(profile.user),
        'connections': [P.person(other) for other in connections],
        'certificates': [{
            'title': entry.title, 'url': entry.event_url, 'description': entry.description or 'Certificate of participation',
            'when': entry.when, 'hours': float(entry.cpd_hours) if entry.cpd_hours else None, 'verifyUrl': entry.link,
        } for entry in certificates],
        'badges': badges,
        'experiences': [{'title': item.title, 'organization': item.organization, 'start': item.start_year,
                         'end': item.end_year, 'description': item.description} for item in experiences],
        'qualifications': [{'title': item.title, 'organization': item.organization, 'start': item.start_year,
                            'end': item.end_year, 'description': item.description}
                           for item in (profile.qualifications.all() if show['qualifications'] else [])],
        'yearsTeaching': (timezone.localdate().year - first_year) if first_year else None,
        'posts': [P.post(update, request.user, request) for update in updates],
        'reactionKinds': P.REACTION_KINDS,
        'completeness': percent,
        'missing': missing[:3],
        'canPublish': can_publish,
        'cannotPublishReason': cannot_publish_reason,
        'messageUrl': reverse('profiles:compose', args=[profile.username])
        if request.user.is_authenticated and not is_owner and profile.is_visible else None,
        'reportUrl': reverse('profiles:report', args=['profile', profile.pk])
        if request.user.is_authenticated and not is_owner and profile.is_visible else None,
    }, title=f'{profile.full_name}' + (f' — {profile.headline}' if profile.headline else ''),
        description=(f'{profile.headline}. ' if profile.headline else '')
        + f'{profile.full_name} on ELTAN, the English Language Teachers Association of Nigeria.',
        noindex=not profile.is_visible,
        canonical=share_url if profile.is_visible else None,
        image=request.build_absolute_uri(profile.photo.url) if profile.is_visible and profile.photo else None)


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
    return render_page(request, 'Profiles/Edit', _editor_props(request, profile, form, qualifications, experiences, percent, missing),
                       title='Edit your eProfile', noindex=True)


ENTRY_FIELDS = ('title', 'organization', 'start_year', 'end_year', 'description')


def _entries(formset):
    """A formset's rows as plain values, as the member last saw or typed them."""
    rows = []
    for form in formset.forms:
        if formset.is_bound:
            value = lambda name, f=form: f.data.get(f.add_prefix(name), '')
            rows.append({'id': value('id') or None, **{name: value(name) for name in ENTRY_FIELDS},
                         'deleted': bool(value('DELETE'))})
        elif form.instance.pk:
            rows.append({'id': form.instance.pk, **{name: getattr(form.instance, name) or '' for name in ENTRY_FIELDS},
                         'deleted': False})
    return rows


def _formset_errors(formset):
    errors = {}
    if not formset.is_bound:
        return errors
    for form in formset.forms:
        for name, messages_ in form.errors.items():
            errors[form.add_prefix(name if name != '__all__' else 'title')] = str(messages_[0])
    if formset.non_form_errors():
        errors[formset.prefix] = str(formset.non_form_errors()[0])
    return errors


def _editor_props(request, profile, form, qualifications, experiences, percent, missing):
    from .forms import VISIBILITY_FIELDS, VISIBILITY_GROUPS
    from .models import STATE_CHOICES, TEACHING_LEVELS, VISIBILITY_CHOICES

    fields = ('username', 'headline', 'institution', 'state', 'bio', 'specializations', 'phone')
    if form.is_bound:
        values = {name: request.POST.get(name, '') for name in fields}
        values['teaching_levels'] = request.POST.getlist('teaching_levels')
        values.update({name: request.POST.get(name, '') for name, _ in VISIBILITY_FIELDS})
    else:
        values = {name: getattr(profile, name) or '' for name in fields}
        values['teaching_levels'] = profile.teaching_level_list
        values.update({name: getattr(profile, name) for name, _ in VISIBILITY_FIELDS})
    labels = dict(VISIBILITY_FIELDS)
    errors = {**form_errors(form), **_formset_errors(qualifications), **_formset_errors(experiences)}
    return {
        'errors': errors,
        'values': values,
        'photo': P._media(profile.photo),
        'cover': P._media(profile.cover),
        'name': profile.full_name,
        'initials': profile.initials,
        'email': request.user.email,
        'profileUrl': profile.get_absolute_url(),
        'siteUrl': request.build_absolute_uri('/members/'),
        'qualifications': _entries(qualifications),
        'experiences': _entries(experiences),
        'states': [{'value': value, 'label': label} for value, label in STATE_CHOICES],
        'levels': [{'value': value, 'label': label} for value, label in TEACHING_LEVELS],
        'visibilityChoices': [{'value': value, 'label': label} for value, label in VISIBILITY_CHOICES],
        'visibilityGroups': [{'title': title, 'fields': [{'name': f'{name}_visibility', 'label': labels[f'{name}_visibility']}
                                                         for name in names]} for title, _, names in VISIBILITY_GROUPS],
        'completeness': percent,
        'missing': missing,
        'maxEntries': {'qualifications': qualifications.max_num, 'experiences': experiences.max_num},
    }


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
            messages.success(request, 'Your profile is published. It now appears in eProfiles.')
    else:
        services.unpublish(profile)
        messages.success(request, 'Your profile is unpublished. Only you can see it now.')
    return redirect(profile.get_absolute_url())


@login_required
def privacy(request):
    """Unpublish, and the request to delete the account altogether."""
    profile = Profile.for_user(request.user)
    if request.method == 'POST' and request.POST.get('section') == 'messaging':
        privacy_choice = request.POST.get('message_privacy')
        if privacy_choice in dict(Profile.MESSAGE_PRIVACY_CHOICES):
            profile.message_privacy = privacy_choice
        profile.message_emails = request.POST.get('message_emails') == '1'
        profile.save(update_fields=['message_privacy', 'message_emails'])
        messages.success(request, 'Messaging settings saved.')
        return redirect('profiles:privacy')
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
    return render_page(request, 'Profiles/Privacy', {
        'errors': form_errors(form),
        'published': profile.is_published,
        'profileUrl': profile.get_absolute_url(),
        'pending': pending.created_at if pending else None,
        'confirmLabel': str(form.fields['confirm'].label),
        'reason': request.POST.get('reason', ''),
        'messaging': {
            'privacy': profile.message_privacy, 'emails': profile.message_emails,
            'choices': [{'value': v, 'label': l} for v, l in Profile.MESSAGE_PRIVACY_CHOICES],
            'blocked': [{'name': b.blocked.get_full_name() or 'ELTAN member',
                         'unblockUrl': reverse('profiles:block', args=[b.blocked.profile.username])}
                        for b in request.user.blocks_made.select_related('blocked__profile')
                        if getattr(b.blocked, 'profile', None) and b.blocked.profile.username],
        },
    }, title='Privacy and account', noindex=True)


# --- connections (PR-6) ------------------------------------------------------------

@login_required
def connections(request):
    user = request.user
    incoming = list(Connection.objects.filter(recipient=user, status=Connection.PENDING)
                    .select_related('requester__profile'))
    outgoing = list(Connection.objects.filter(requester=user, status=Connection.PENDING)
                    .select_related('recipient__profile'))
    accepted = (Connection.objects.filter(Q(requester=user) | Q(recipient=user), status=Connection.ACCEPTED)
                .select_related('requester__profile', 'recipient__profile')
                .order_by(F('responded_at').desc(nulls_last=True), '-created_at'))
    connected = []
    for link in accepted:
        other = link.recipient if link.requester_id == user.pk else link.requester
        profile = getattr(other, 'profile', None)
        if profile is not None:
            connected.append((profile, link.responded_at or link.created_at))

    tab = request.GET.get('tab')
    if tab not in ('connections', 'invitations', 'sent'):
        tab = 'invitations' if incoming else 'connections'
    side = _network_sidebar(request)
    my_profile = side.get('my_profile')
    suggestions = _card_facts(services.people_you_may_know(user, limit=6), services.viewer_level(user))
    return render_page(request, 'Profiles/Network', {
        'side': P.sidebar(request, side),
        'tab': tab,
        'incoming': [{**P.person(c.requester.profile), 'id': c.pk, 'since': c.created_at,
                      'respondUrl': reverse('profiles:respond', args=[c.pk])} for c in incoming
                     if getattr(c.requester, 'profile', None)],
        'outgoing': [{**P.person(c.recipient.profile), 'id': c.pk, 'since': c.created_at,
                      'withdrawUrl': reverse('profiles:disconnect', args=[c.recipient.profile.username])} for c in outgoing
                     if getattr(c.recipient, 'profile', None)],
        'connected': [{**P.person(profile), 'since': since,
                       'removeUrl': reverse('profiles:disconnect', args=[profile.username])} for profile, since in connected],
        'suggestions': [P.card(profile) for profile in suggestions],
        'canConnect': bool(my_profile and my_profile.is_published),
    }, title='My network')


@members_only('community')
@require_POST
def connect(request, username):
    profile = get_object_or_404(Profile, username=username)
    try:
        connection = services.request_connection(request.user, profile)
    except services.NetworkError as exc:
        if _wants_json(request):
            return JsonResponse({'error': str(exc)}, status=400)
        messages.error(request, str(exc))
    else:
        if _wants_json(request):
            accepted = connection and connection.status == Connection.ACCEPTED
            return JsonResponse({'connection': 'connected' if accepted else 'sent'})
        if connection and connection.status == Connection.ACCEPTED:
            messages.success(request, f'You are connected with {profile.full_name}.')
        else:
            messages.success(request, f'Connection request sent to {profile.full_name}.')
    return redirect(_safe_next(request, profile.get_absolute_url()))


@members_only('community')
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
    return redirect(_safe_next(request, reverse('profiles:connections')))


@login_required
@require_POST
def disconnect(request, username):
    profile = get_object_or_404(Profile, username=username)
    if services.remove_connection(request.user, profile.user):
        messages.success(request, 'Done.')
    return redirect(_safe_next(request, profile.get_absolute_url()))


# --- updates and the feed (PR-8) -----------------------------------------------------

def _safe_next(request, default):
    """A same-site address to return to, or the default."""
    target = request.POST.get('next') or request.GET.get('next') or ''
    if target and url_has_allowed_host_and_scheme(target, {request.get_host()}, request.is_secure()):
        return target
    return default


def _wants_json(request):
    return 'application/json' in request.headers.get('Accept', '')


def home(request):
    """eProfiles' front door: the feed for members, the directory for visitors."""
    if request.user.is_authenticated:
        return feed(request)
    return directory(request)


@login_required
def feed(request):
    may_take_part = has_member_access(request.user)
    if request.method == 'POST' and not may_take_part:
        messages.info(request, members_only_message('community'))
        return redirect('profiles:home')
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
                else 'Thank you — your post will appear once an admin has approved it.',
            )
            return redirect('profiles:home')

    scope = services.FEED_NETWORK if request.GET.get('show') == 'network' else services.FEED_ALL
    page = Paginator(services.feed_for(request.user, scope), 15).get_page(request.GET.get('page'))
    posts = [P.post(update, request.user, request) for update in services.decorate(page.object_list, request.user)]
    next_page = page.next_page_number() if page.has_next() else None
    if request.GET.get('partial') == '1':
        # "Show more" fetches the next page of posts and appends them.
        return JsonResponse({'posts': posts, 'nextPage': next_page}, encoder=PropsEncoder)

    today = timezone.localdate()
    side = _network_sidebar(request)
    my_profile = side.get('my_profile')
    events = (Events.objects.filter(is_published=True)
              .filter(Q(event_date__gte=today) | Q(event_end_date__gte=today)).order_by('event_date')[:3])
    return render_page(request, 'Profiles/Feed', {
        'side': P.sidebar(request, side),
        'errors': form_errors(form),
        'scope': scope,
        'posts': posts,
        'nextPage': next_page,
        'canPost': bool(may_take_part and my_profile and my_profile.is_published and not my_profile.is_suspended),
        'mayTakePart': may_take_part,
        'subscribeUrl': reverse('subscribe'),
        'postVisibility': my_profile.updates_visibility if my_profile else 'members',
        'hasConnections': bool(Connection.connected_user_ids(request.user)),
        'suggestions': [P.card(p) for p in services.people_you_may_know(request.user)],
        'events': [{'title': e.event_title, 'date': e.event_date, 'location': e.event_location,
                    'url': reverse('events:detail', args=[e.pk])} for e in events],
        'reactionKinds': P.REACTION_KINDS,
    }, title='eProfiles feed')


REACTIONS = [(kind, label, Reaction.ICONS[kind]) for kind, label in Reaction.KIND_CHOICES]


def post(request, pk):
    """One post with all its comments: the link that is shared."""
    update = get_object_or_404(Update.objects.select_related('author__profile'), pk=pk)
    if not services.can_read(request.user, update):
        raise Http404('No such post.')
    decorated = services.decorate([update], request.user, comments_per_post=None)[0]
    author = getattr(update.author, 'profile', None)
    return render_page(request, 'Profiles/Post', {
        'post': P.post(decorated, request.user, request),
        'reactionKinds': P.REACTION_KINDS,
    }, title=f'{author.full_name if author else "A member"} on ELTAN eProfiles',
        description=update.text[:160])


def thread(request, pk):
    """The same post as data, with every comment, for the viewer that opens over the feed."""
    update = get_object_or_404(Update.objects.select_related('author__profile'), pk=pk)
    if not services.can_read(request.user, update):
        raise Http404('No such post.')
    decorated = services.decorate([update], request.user, comments_per_post=None)[0]
    return JsonResponse({'post': P.post(decorated, request.user, request)}, encoder=PropsEncoder)


REACTIONS_PER_PAGE = 30


def reactions(request, pk):
    """Who reacted to a post, and how: for anyone signed in who may read the post."""
    return _who_reacted(request, get_object_or_404(Update, pk=pk), services.can_read)


def comment_reactions(request, pk):
    comment = get_object_or_404(Comment.objects.select_related('update'), pk=pk)
    return _who_reacted(request, comment, services.can_read_comment)


def _who_reacted(request, target, may_read):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Sign in to see who reacted.'}, status=403)
    if not may_read(request.user, target):
        raise Http404('Not available.')
    tally = dict(target.reactions.values_list('kind').annotate(n=Count('pk')))
    shown = services.reactions_shown(request.user, target)
    kind = request.GET.get('kind')
    if kind in dict(Reaction.KIND_CHOICES):
        shown = shown.filter(kind=kind)
    else:
        kind = None
    page = Paginator(shown, REACTIONS_PER_PAGE).get_page(request.GET.get('page'))
    rows = list(page.object_list)
    states = _connection_states(request.user, [row.user.profile for row in rows])
    mine = Profile.objects.filter(user=request.user).first()
    may_connect = bool(mine and mine.is_visible and has_member_access(request.user))
    people = []
    for row in rows:
        state = states.get(row.user_id, '')
        people.append({
            **P.person(row.user.profile), 'kind': row.kind, 'isMe': row.user_id == request.user.pk,
            'connection': state[0] if isinstance(state, tuple) else state,
            'connectUrl': reverse('profiles:connect', args=[row.user.profile.username])
            if may_connect and row.user_id != request.user.pk else None,
        })
    total = tally.get(kind, 0) if kind else sum(tally.values())
    return JsonResponse({
        'total': sum(tally.values()), 'counts': tally, 'people': people,
        'unlisted': total - page.paginator.count,        # members whose profiles are not published now
        'nextPage': page.next_page_number() if page.has_next() else None,
    }, encoder=PropsEncoder)


@members_only('community')
@require_POST
def react(request, pk):
    update = get_object_or_404(Update, pk=pk)
    kind = request.POST.get('kind') or None
    try:
        mine = services.react(request.user, update, kind)
    except services.NetworkError as exc:
        if _wants_json(request):
            return JsonResponse({'error': str(exc)}, status=400)
        messages.error(request, str(exc))
        return redirect(_safe_next(request, update.get_absolute_url()))
    if _wants_json(request):
        decorated = services.decorate([update], request.user, comments_per_post=0)[0]
        return JsonResponse({**P.reaction_summary(decorated), 'mine': mine})
    return redirect(_safe_next(request, update.get_absolute_url()))


@members_only('community')
@require_POST
def comment(request, pk):
    update = get_object_or_404(Update, pk=pk)
    try:
        answering = None
        if request.POST.get('answering'):
            answering = Comment.objects.filter(pk=request.POST['answering'], update=update).first() \
                if request.POST['answering'].isdecimal() else None
            if answering is None:
                raise services.NetworkError('The comment you are replying to is no longer available.')
        new = services.add_comment(request.user, update, request.POST.get('text'), answering)
    except services.NetworkError as exc:
        if _wants_json(request):
            return JsonResponse({'error': str(exc)}, status=400)
        messages.error(request, str(exc))
        return redirect(_safe_next(request, update.get_absolute_url()))
    if _wants_json(request):
        services.decorate_comments([new], request.user)
        return JsonResponse({'comment': P.comment(new, request.user),
                             'total': Comment.shown().filter(update=update).count()}, encoder=PropsEncoder)
    return redirect(_safe_next(request, update.get_absolute_url()) + f'#comment-{new.pk}')


@members_only('community')
@require_POST
def react_comment(request, pk):
    target = get_object_or_404(Comment.objects.select_related('update'), pk=pk)
    try:
        services.react_to_comment(request.user, target, request.POST.get('kind') or None)
    except services.NetworkError as exc:
        if _wants_json(request):
            return JsonResponse({'error': str(exc)}, status=400)
        messages.error(request, str(exc))
    else:
        if _wants_json(request):
            return JsonResponse(P.comment_reactions(services.decorate_comments([target], request.user)[0]))
    return redirect(_safe_next(request, target.update.get_absolute_url()))


@login_required
@require_POST
def delete_comment(request, pk):
    target = get_object_or_404(Comment.objects.select_related('update'), pk=pk)
    try:
        services.delete_comment(request.user, target)
    except services.NetworkError as exc:
        if _wants_json(request):
            return JsonResponse({'error': str(exc)}, status=400)
        messages.error(request, str(exc))
    else:
        if _wants_json(request):
            return JsonResponse({'ok': True, 'total': Comment.shown().filter(update=target.update).count()})
        messages.success(request, 'Comment deleted.')
    return redirect(_safe_next(request, target.update.get_absolute_url()))


@login_required
@require_POST
def delete_update(request, pk):
    update = get_object_or_404(Update, pk=pk, author=request.user)
    update.delete()
    if _wants_json(request):
        return JsonResponse({'ok': True})
    messages.success(request, 'Your update has been deleted.')
    return redirect(_safe_next(request, reverse('profiles:home')))


# --- reports (PR-11) ---------------------------------------------------------------

@login_required
def report(request, kind, pk):
    if kind == 'profile':
        target = get_object_or_404(Profile, pk=pk)
        back = target.get_absolute_url()
        target_kwargs = {'profile': target}
    elif kind == 'update':
        target = get_object_or_404(Update, pk=pk)
        back = _safe_next(request, reverse('profiles:home'))
        target_kwargs = {'update': target}
    elif kind == 'comment':
        target = get_object_or_404(Comment, pk=pk)
        back = _safe_next(request, target.update.get_absolute_url())
        target_kwargs = {'comment': target}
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
        return redirect(_safe_next(request, back))
    from .models import Report

    next_url = request.GET.get('next', '')
    if kind == 'profile':
        what, excerpt = f"{target.full_name}'s profile", ''
    else:
        what, excerpt = ('a comment' if kind == 'comment' else 'a post'), target.text[:300]
    return render_page(request, 'Profiles/Report', {
        'errors': form_errors(form),
        'what': what,
        'excerpt': excerpt,
        'reasons': [{'value': value, 'label': label} for value, label in Report.REASON_CHOICES],
        'values': {'reason': request.POST.get('reason', ''), 'details': request.POST.get('details', '')},
        'next': next_url,
        'cancelUrl': _safe_next(request, back),
    }, title='Report', noindex=True)


# --- notifications (PR-10) ------------------------------------------------------------

@login_required
def notifications(request):
    items = list(Notification.objects.filter(user=request.user).select_related('actor__profile')[:50])
    Notification.objects.filter(user=request.user, read_at__isnull=True).update(read_at=timezone.now())
    return render_page(request, 'Profiles/Notifications', {
        'side': P.sidebar(request, _network_sidebar(request)),
        'items': [{
            'id': item.id, 'kind': item.kind, 'message': item.message, 'url': item.url,
            'unread': item.read_at is None, 'createdAt': item.created_at,
            'actor': P.person(getattr(item.actor, 'profile', None)) if item.actor_id else None,
        } for item in items],
    }, title='Notifications')
