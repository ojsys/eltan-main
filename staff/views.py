"""The staff desk: run events and edit the site without the full admin."""

from datetime import timedelta

from django.contrib import messages
from django.contrib.admin.models import ADDITION, CHANGE, DELETION
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from events.models import EventRegistration, EventSetup, EventType
from frontend import serializers as ser
from frontend.forms import form_schema, formset_schema
from frontend.inertia import render_page
from gallery.images import limits
from gallery.models import Album
from gallery.services import arrange_from_post
from gallery.views import photo_props
from membership.models import EltanConferenceRegistration, Events, Subscription

from .access import can, record, require, staff_required
from .content import BY_SLUG, CONTENT, SINGLE_BY_SLUG, SINGLES
from .forms import AlbumForm, EventForm, SpeakerFormSet, question_formset, save_in_order, setup_of

PER_PAGE = 25
ALBUMS = {'slug': 'gallery', 'plural': 'Photo albums', 'single': 'photo album', 'icon': 'gallery',
          'about': 'Photos from events, on the Gallery page.', 'where': '/gallery/',
          'liveLabels': ('On the site', 'Hidden'), 'ordered': False}
CONFIRMED = Q(registrations__status=EventRegistration.CONFIRMED)


# --- the shell: what this person may open ------------------------------------

def _may_edit_events(user, action='change'):
    return can(user, action, Events) and can(user, action, EventSetup)


def _may_open(user, model):
    return can(user, 'view', model) or can(user, 'change', model)


def _desk(user):
    groups = [{'title': '', 'items': [{'label': 'Overview', 'url': reverse('staff:home'), 'icon': 'overview', 'exact': True}]}]
    if _may_open(user, Events):
        groups[0]['items'].append({'label': 'Events', 'url': reverse('staff:events'), 'icon': 'events'})
    content = [{'label': c.plural, 'url': reverse('staff:content', args=[c.slug]), 'icon': c.icon, 'about': c.about}
               for c in CONTENT if _may_open(user, c.model)]
    singles = [{'label': s.title, 'url': reverse('staff:single', args=[s.slug]), 'icon': s.icon, 'about': s.about}
               for s in SINGLES if can(user, 'change', s.model)]
    if _may_open(user, Album):
        content.append({'label': ALBUMS['plural'], 'url': reverse('staff:albums'), 'icon': ALBUMS['icon'], 'about': ALBUMS['about']})
    more = []
    more.append({'label': 'Conference payments', 'url': reverse('conference_verification'), 'icon': 'payments'})
    more.append({'label': 'Full admin', 'url': reverse('admin:index'), 'icon': 'admin'})
    for title, items in (('Site content', singles + content), ('More', more)):
        if items:
            groups.append({'title': title, 'items': items})
    return {'groups': groups, 'canCreateEvent': _may_edit_events(user, 'add'), 'newEventUrl': reverse('staff:event_new')}


def _page(request, component, props, title):
    return render_page(request, component, {'desk': _desk(request.user), **props}, title=title, noindex=True)


# --- events --------------------------------------------------------------------

def _status(event, setup):
    if setup:
        return setup.status()
    if not event.is_published:
        return EventSetup.DRAFT
    today = timezone.localdate()
    if (event.event_end_date or event.event_date) < today:
        return EventSetup.COMPLETED
    return EventSetup.UPCOMING if event.event_date > today else EventSetup.ONGOING


def _event_row(event, user):
    setup = setup_of(event)
    status = _status(event, setup)
    here = bool(setup and setup.accepts_registrations)
    return {
        'id': event.pk, 'title': event.event_title, 'start': event.event_date,
        'end': event.event_end_date if event.event_end_date and event.event_end_date != event.event_date else None,
        'time': f'{timezone.localtime(setup.starts_at):%H:%M}' if setup and setup.starts_at else '',
        'image': ser.media_url(event.event_image),
        'category': ser.event_category(setup.event_type) if setup else None,
        'status': status, 'statusLabel': EventSetup.STATUS_LABELS[status],
        'registeredHere': here, 'registered': getattr(event, 'confirmed', 0), 'capacity': event.capacity,
        'url': reverse('staff:event_edit', args=[event.pk]), 'pageUrl': reverse('events:detail', args=[event.pk]),
        'copyUrl': f"{reverse('staff:event_new')}?copy={event.pk}" if _may_edit_events(user, 'add') else '',
    }


def _events():
    return Events.objects.select_related('setup__event_type').annotate(confirmed=Count('registrations', filter=CONFIRMED))


def _ends_from(day):
    return Q(event_end_date__gte=day) | Q(event_end_date__isnull=True, event_date__gte=day)


@staff_required
def event_list(request):
    if not _may_open(request.user, Events):
        require(request.user, 'view', Events)
    coming = _ends_from(timezone.localdate())
    tabs = {
        'upcoming': Events.objects.filter(coming, is_published=True),
        'drafts': Events.objects.filter(is_published=False),
        'past': Events.objects.filter(is_published=True).exclude(coming),
    }
    tab = request.GET.get('tab')
    if tab not in tabs:
        tab = 'upcoming'
    query = (request.GET.get('q') or '').strip()
    if query:
        events = _events().filter(Q(event_title__icontains=query) | Q(event_location__icontains=query)).order_by('-event_date')
        tab = ''
    else:
        events = _events().filter(pk__in=tabs[tab].values('pk')).order_by('event_date' if tab == 'upcoming' else '-event_date', 'pk')
    page = Paginator(events, PER_PAGE).get_page(request.GET.get('page'))
    return _page(request, 'Desk/Events', {
        'rows': [_event_row(event, request.user) for event in page],
        'tabs': [{'key': key, 'count': rows.count()} for key, rows in tabs.items()],
        'tab': tab, 'query': query, 'page': page.number, 'pages': page.paginator.num_pages,
    }, 'Events')


def _event_form_page(request, form, speakers, questions, *, event=None, source=None):
    categories = [{**ser.event_category(t), 'id': str(t.pk), 'howEarned': t.how_it_is_earned, 'mode': t.default_mode,
                   'certificateTitle': t.default_certificate_title} for t in form.fields['event_type'].queryset]
    props = {
        'form': form_schema(form), 'speakers': formset_schema(speakers), 'questions': formset_schema(questions),
        'categories': categories, 'action': request.get_full_path(), 'event': None,
        'copyOf': source.event_title if source else '', 'recent': [], 'saved': '',
    }
    if event:
        setup = setup_of(event)
        row = _event_row(event, request.user)
        user = request.user
        registrations = event.registrations.count()
        props['saved'] = event.updated_at.isoformat() if event.updated_at else ''
        props['event'] = {
            **row, 'published': event.is_published, 'registered': event.registrations.filter(status=EventRegistration.CONFIRMED).count(),
            'answered': event.registrations.filter(response__isnull=False).count(),
            'registrantsUrl': f"{reverse('admin:events_eventregistration_changelist')}?event__id__exact={event.pk}"
            if row['registeredHere'] and _may_open(user, EventRegistration) else '',
            'checkInUrl': reverse('events:check_in', args=[event.pk])
            if row['registeredHere'] and can(user, 'change', EventRegistration) else '',
            'adminUrl': reverse('admin:membership_events_change', args=[event.pk]),
            'unpublishUrl': reverse('staff:event_unpublish', args=[event.pk]) if event.is_published else '',
            'deleteUrl': reverse('staff:event_delete', args=[event.pk])
            if not event.is_published and not registrations and can(user, 'delete', Events) else '',
            'surveyDeadline': setup.activity_deadline if setup and setup.has_survey_window and setup.accepts_registrations else None,
        }
    elif not source:
        recent = Events.objects.filter(setup__isnull=False).select_related('setup__event_type').order_by('-event_date')[:6]
        props['recent'] = [_event_row(e, request.user) for e in recent]
    return _page(request, 'Desk/EventForm', props, event.event_title if event else 'Create an event')


def _save_event(request, form, speakers, questions, publish):
    """Everything on the page, or nothing."""
    with transaction.atomic():
        form.instance.is_published = publish
        event = form.save_event()
        for formset in (speakers, questions):
            formset.instance = event
            save_in_order(formset)
        form.save_setup(event)
    return event


@staff_required
def event_new(request):
    require(request.user, 'add', Events, EventSetup)
    source = None
    if request.GET.get('copy', '').isdigit():
        source = get_object_or_404(Events.objects.select_related('setup__event_type'), pk=request.GET['copy'])
    if request.method == 'POST':
        publish = 'publish' in request.POST
        form = EventForm(request.POST, request.FILES, publishing=publish, source=source)
        speakers = SpeakerFormSet(request.POST, request.FILES, prefix='speakers')
        questions = question_formset(request.POST)
        if all([form.is_valid(), speakers.is_valid(), questions.is_valid()]):
            event = _save_event(request, form, speakers, questions, publish)
            if source:
                _copy_design(source, event)
            record(request, event, ADDITION)
            messages.success(request, 'Your event is live.' if publish else 'Draft saved. Only staff can see it.')
            return redirect('staff:event_edit', pk=event.pk)
    else:
        category = EventType.objects.filter(is_active=True, slug=request.GET.get('category', '')).first()
        initial = {'event_type': category.pk, 'mode': category.default_mode,
                   'certificate_title': category.default_certificate_title} if category else {}
        form = EventForm(initial=initial, source=source)
        speakers = SpeakerFormSet(prefix='speakers')
        if source:
            people = list(source.speakers.values('name', 'role', 'bio'))
            speakers = SpeakerFormSet(prefix='speakers', initial=people)
            speakers.extra = len(people)
        questions = question_formset(source=source)
    return _event_form_page(request, form, speakers, questions, source=source)


def _copy_design(source, event):
    """Speakers' photos, and the artwork set in the admin, follow a duplicated event."""
    photos = {speaker.name: speaker.photo.name for speaker in source.speakers.all() if speaker.photo}
    for speaker in event.speakers.filter(photo='', name__in=photos):
        speaker.photo = photos[speaker.name]
        speaker.save(update_fields=['photo'])
    old, new = setup_of(source), setup_of(event)
    if not old or not new:
        return
    names = ('certificate_design', 'certificate_template', 'certificate_name_x', 'certificate_name_baseline',
             'certificate_name_max_width', 'certificate_name_font_size', 'badge_image', 'badge_label')
    EventSetup.objects.filter(pk=new.pk).update(**EventSetup.objects.filter(pk=old.pk).values(*names).get())


@staff_required
def event_edit(request, pk):
    require(request.user, 'change', Events, EventSetup)
    event = get_object_or_404(Events.objects.select_related('setup__event_type'), pk=pk)
    if request.method == 'POST':
        publish = event.is_published or 'publish' in request.POST
        newly = publish and not event.is_published
        form = EventForm(request.POST, request.FILES, instance=event, publishing=publish)
        speakers = SpeakerFormSet(request.POST, request.FILES, instance=event, prefix='speakers')
        questions = question_formset(request.POST, event=event)
        if all([form.is_valid(), speakers.is_valid(), questions.is_valid()]):
            _save_event(request, form, speakers, questions, publish)
            record(request, event, CHANGE)
            messages.success(request, 'Your event is live.' if newly else 'Changes saved.')
            return redirect('staff:event_edit', pk=event.pk)
        # Validation writes onto the instance; the page heading keeps what is saved.
        event = Events.objects.select_related('setup__event_type').get(pk=pk)
    else:
        form = EventForm(instance=event)
        speakers = SpeakerFormSet(instance=event, prefix='speakers')
        questions = question_formset(event=event)
    return _event_form_page(request, form, speakers, questions, event=event)


@staff_required
@require_POST
def event_unpublish(request, pk):
    require(request.user, 'change', Events)
    event = get_object_or_404(Events, pk=pk)
    event.is_published = False
    event.save(update_fields=['is_published', 'updated_at'])
    record(request, event, CHANGE, 'Moved to drafts')
    messages.success(request, 'Moved to drafts. Visitors can no longer see it.')
    return redirect('staff:event_edit', pk=pk)


@staff_required
@require_POST
def event_delete(request, pk):
    require(request.user, 'delete', Events)
    event = get_object_or_404(Events, pk=pk)
    if event.is_published or event.registrations.exists():
        messages.error(request, 'Only a draft that nobody has registered for can be deleted.')
        return redirect('staff:event_edit', pk=pk)
    record(request, event, DELETION)
    event.delete()
    messages.success(request, 'Draft deleted.')
    return redirect('staff:events')


# --- everything else on the site -------------------------------------------------

def _content(slug):
    if slug not in BY_SLUG:
        raise Http404
    return BY_SLUG[slug]


def _text(obj, name):
    if not name:
        return ''
    display = getattr(obj, f'get_{name}_display', None)
    return ser.excerpt(str(display() if display else getattr(obj, name) or ''), 24)


def _describe(content):
    return {'slug': content.slug, 'plural': content.plural, 'single': content.single, 'about': content.about,
            'icon': content.icon, 'where': content.where, 'url': reverse('staff:content', args=[content.slug]),
            'liveLabels': content.live_labels, 'ordered': content.ordered}


@staff_required
def content_list(request, slug):
    content = _content(slug)
    if not _may_open(request.user, content.model):
        require(request.user, 'view', content.model)
    editable = can(request.user, 'change', content.model)
    query = (request.GET.get('q') or '').strip()
    objects = content.queryset()
    if query and content.search:
        wanted = Q()
        for name in content.search:
            wanted |= Q(**{f'{name}__icontains': query})
        objects = objects.filter(wanted)
    page = Paginator(objects, PER_PAGE).get_page(request.GET.get('page'))
    rows = [{
        'id': obj.pk, 'title': _text(obj, content.title) or 'Untitled', 'subtitle': _text(obj, content.subtitle),
        'image': ser.media_url(getattr(obj, content.image)) if content.image else None,
        'live': bool(getattr(obj, content.live)) if content.live else None,
        'url': reverse('staff:content_edit', args=[slug, obj.pk]) if editable else '',
        'showUrl': reverse('staff:content_show', args=[slug, obj.pk]) if editable and content.live else '',
        'moveUrl': reverse('staff:content_move', args=[slug, obj.pk]) if editable and content.ordered and not query else '',
    } for obj in page]
    return _page(request, 'Desk/ContentList', {
        'content': _describe(content), 'rows': rows, 'query': query, 'searchable': bool(content.search),
        'total': page.paginator.count, 'page': page.number, 'pages': page.paginator.num_pages,
        'newUrl': reverse('staff:content_new', args=[slug]) if can(request.user, 'add', content.model) else '',
    }, content.plural)


def _content_form(request, content, obj=None):
    form_class = content.form_class()
    if request.method == 'POST':
        form = form_class(request.POST, request.FILES, instance=obj)
        if form.is_valid():
            saved = form.save()
            record(request, saved, CHANGE if obj else ADDITION)
            messages.success(request, 'Changes saved.' if obj else f'Added to {content.plural}.')
            return redirect('staff:content', slug=content.slug)
    else:
        form = form_class(instance=obj)
    deletable = obj and content.deletable and can(request.user, 'delete', content.model)
    return _page(request, 'Desk/ContentForm', {
        'heading': f'Edit {content.single}' if obj else f'Add a {content.single}', 'about': '',
        'back': {'label': content.plural, 'url': reverse('staff:content', args=[content.slug])},
        'sections': [{'title': '', 'form': form_schema(form)}], 'action': request.path, 'where': content.where,
        'deleteUrl': reverse('staff:content_delete', args=[content.slug, obj.pk]) if deletable else '',
        'single': content.single, 'saved': str(obj.pk) if obj else 'new',
    }, content.plural)


@staff_required
def content_new(request, slug):
    content = _content(slug)
    require(request.user, 'add', content.model)
    return _content_form(request, content)


@staff_required
def content_edit(request, slug, pk):
    content = _content(slug)
    require(request.user, 'change', content.model)
    return _content_form(request, content, get_object_or_404(content.model, pk=pk))


@staff_required
@require_POST
def content_delete(request, slug, pk):
    content = _content(slug)
    require(request.user, 'delete', content.model)
    if not content.deletable:
        raise Http404
    obj = get_object_or_404(content.model, pk=pk)
    record(request, obj, DELETION)
    obj.delete()
    messages.success(request, f'Deleted the {content.single}.')
    return redirect('staff:content', slug=slug)


def _back_to_list(request, slug):
    page = request.POST.get('page', '')
    return redirect(reverse('staff:content', args=[slug]) + (f'?page={page}' if page.isdigit() and page != '1' else ''))


@staff_required
@require_POST
def content_move(request, slug, pk):
    content = _content(slug)
    require(request.user, 'change', content.model)
    if not content.ordered:
        raise Http404
    obj = get_object_or_404(content.model, pk=pk)
    obj.up() if request.POST.get('direction') == 'up' else obj.down()
    return _back_to_list(request, slug)


@staff_required
@require_POST
def content_show(request, slug, pk):
    """Put something on the site, or take it off, from the list."""
    content = _content(slug)
    require(request.user, 'change', content.model)
    if not content.live:
        raise Http404
    obj = get_object_or_404(content.model, pk=pk)
    live = request.POST.get('live') == '1'
    content.model._default_manager.filter(pk=pk).update(**{content.live: live})
    record(request, obj, CHANGE, content.live_labels[0 if live else 1])
    return _back_to_list(request, slug)


@staff_required
def single_edit(request, slug):
    if slug not in SINGLE_BY_SLUG:
        raise Http404
    single = SINGLE_BY_SLUG[slug]
    require(request.user, 'change', single.model)
    instance = single.instance()
    if request.method == 'POST':
        form = single.form_class()(request.POST, request.FILES, instance=instance)
        if form.is_valid():
            record(request, form.save(), CHANGE)
            messages.success(request, 'Changes saved.')
            return redirect('staff:single', slug=slug)
    else:
        form = single.form_class()(instance=instance)
    schema = form_schema(form)
    fields = {f['name']: f for f in schema['fields']}
    return _page(request, 'Desk/ContentForm', {
        'heading': single.title, 'about': single.about, 'back': None, 'where': single.where,
        'sections': [{'title': title, 'form': {**schema, 'fields': [fields[name] for name in names],
                                               'error': schema['error'] if i == 0 else ''}}
                     for i, (title, names) in enumerate(single.sections)],
        'action': request.path, 'deleteUrl': '', 'single': '',
        'saved': f"{type(instance).objects.values_list('updated_at', flat=True).first()}",
    }, single.title)


# --- photo albums ------------------------------------------------------------------

NO_PHOTOS = 'Add at least one photo before putting the album on the site.'


@staff_required
def album_list(request):
    user = request.user
    if not _may_open(user, Album):
        require(user, 'view', Album)
    query = (request.GET.get('q') or '').strip()
    albums = Album.objects.annotate(photo_count=Count('photos')).select_related('cover').order_by('-date', '-pk')
    if query:
        albums = albums.filter(Q(title__icontains=query) | Q(event__event_title__icontains=query))
    page = Paginator(albums, PER_PAGE).get_page(request.GET.get('page'))
    editable = can(user, 'change', Album)
    rows = [{
        'id': album.pk, 'title': album.title, 'live': album.is_published, 'moveUrl': '',
        'subtitle': f"{album.date:%d %b %Y}, {album.photo_count} photo{'' if album.photo_count == 1 else 's'}",
        'image': ser.media_url(album.cover_photo.thumbnail) if album.photo_count else None,
        'url': reverse('staff:album_edit', args=[album.pk]) if editable else album.get_absolute_url(),
        'showUrl': reverse('staff:album_show', args=[album.pk]) if editable else '',
    } for album in page]
    return _page(request, 'Desk/ContentList', {
        'content': {**ALBUMS, 'url': reverse('staff:albums')}, 'rows': rows, 'query': query, 'searchable': True,
        'total': page.paginator.count, 'page': page.number, 'pages': page.paginator.num_pages,
        'newUrl': reverse('staff:album_new') if can(user, 'add', Album) and editable else '',
    }, ALBUMS['plural'])


def _album_page(request, form, album=None):
    props = {'form': form_schema(form), 'action': request.path, 'backUrl': reverse('staff:albums'), 'album': None}
    if album:
        props.update({
            'album': {
                'title': album.title, 'published': album.is_published, 'coverId': album.cover_id,
                'url': album.get_absolute_url(), 'uploadUrl': reverse('gallery:upload', args=[album.slug]),
                'deleteUrl': reverse('staff:album_delete', args=[album.pk]) if can(request.user, 'delete', Album) else '',
                'saved': album.updated_at,
            },
            'photos': [photo_props(photo) for photo in album.photos.select_related('album')], 'limits': limits(),
        })
    return _page(request, 'Desk/AlbumForm', props, album.title if album else 'Create an album')


@staff_required
def album_new(request):
    require(request.user, 'add', Album)
    require(request.user, 'change', Album)          # the next page, where the photos go
    form = AlbumForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.instance.created_by = request.user
        album = form.save()
        record(request, album, ADDITION)
        messages.success(request, 'Album created. Now add the photos.')
        return redirect('staff:album_edit', pk=album.pk)
    return _album_page(request, form)


@staff_required
def album_edit(request, pk):
    """An album's details and its photos, saved together. Uploads arrive at gallery:upload as they are chosen."""
    require(request.user, 'change', Album)
    album = get_object_or_404(Album, pk=pk)
    if request.method != 'POST':
        return _album_page(request, AlbumForm(instance=album), album)
    show = request.POST.get('publish')
    form = AlbumForm(request.POST, instance=album)
    if form.is_valid() and show == '1' and not album.photos.exclude(
            pk__in=[v for v in request.POST.getlist('delete') if v.isdecimal()]).exists():
        form.add_error(None, NO_PHOTOS)
    if not form.is_valid():
        return _album_page(request, form, Album.objects.get(pk=pk))
    newly = show == '1' and not album.is_published
    if show in ('0', '1'):
        album.is_published = show == '1'
    form.save()
    arrange_from_post(album, request.POST)
    record(request, album, CHANGE)
    messages.success(request, 'The album is on the site.' if newly else 'Changes saved.')
    return redirect('staff:album_edit', pk=pk)


@staff_required
@require_POST
def album_show(request, pk):
    require(request.user, 'change', Album)
    album = get_object_or_404(Album, pk=pk)
    live = request.POST.get('live') == '1'
    if live and not album.photos.exists():
        messages.error(request, NO_PHOTOS)
    else:
        album.is_published = live
        album.save(update_fields=['is_published', 'updated_at'])
        record(request, album, CHANGE, ALBUMS['liveLabels'][0 if live else 1])
    page = request.POST.get('page', '')
    return redirect(reverse('staff:albums') + (f'?page={page}' if page.isdigit() and page != '1' else ''))


@staff_required
@require_POST
def album_delete(request, pk):
    require(request.user, 'delete', Album)
    album = get_object_or_404(Album, pk=pk)
    record(request, album, DELETION)
    album.delete()
    messages.success(request, 'Album deleted.')
    return redirect('staff:albums')


# --- the overview ----------------------------------------------------------------

def _attention(user):
    """Things waiting for someone, each with the page that deals with it."""
    now = timezone.now()
    today = timezone.localdate()
    items = []

    def add(text, url, tone='warning'):
        items.append({'text': text, 'url': url, 'tone': tone})

    def several(count, one, many):
        return f'{count} {one if count == 1 else many}'

    if _may_edit_events(user):
        soon = EventSetup.objects.filter(
            event__is_published=True, is_cancelled=False, accepts_registrations=True, join_link='',
            event__event_date__range=(today, today + timedelta(days=14)),
        ).exclude(mode=EventSetup.IN_PERSON).select_related('event', 'event_type')
        for setup in soon:
            add(f'{setup.title} has no joining link yet.', reverse('staff:event_edit', args=[setup.event_id]))
    if can(user, 'change', EventRegistration):
        ended = EventSetup.objects.filter(
            event__is_published=True, is_cancelled=False, accepts_registrations=True, issues_certificates=True,
            event_type__earned_by=EventType.BY_ATTENDANCE,
            event__event_date__range=(today - timedelta(days=60), today),
        ).select_related('event', 'event_type')
        for setup in ended:
            confirmed = setup.event.registrations.filter(status=EventRegistration.CONFIRMED)
            if setup.end < now and confirmed.exists() and not confirmed.filter(attended_at__isnull=False).exists():
                add(f'{setup.title} has ended. Record who attended.', reverse('events:check_in', args=[setup.event_id]))
    conference = EltanConferenceRegistration.objects.filter(
        payment_status='pending', conference__is_active=True, conference__end_date__gte=today).count()
    if conference:
        add(f"{several(conference, 'conference payment', 'conference payments')} to verify.", reverse('conference_verification'))
    if _may_open(user, Subscription):
        waiting = Subscription.objects.filter(payment_status='paid', certificate_status='pending').count()
        if waiting:
            add(f"{several(waiting, 'paid membership', 'paid memberships')} waiting for a teaching certificate check.",
                f"{reverse('admin:membership_subscription_changelist')}?certificate_status__exact=pending&payment_status__exact=paid")
    from profiles.models import Report
    if _may_open(user, Report):
        reports = Report.objects.filter(status=Report.OPEN).count()
        if reports:
            add(f"{several(reports, 'eProfiles report', 'eProfiles reports')} to review.",
                f"{reverse('admin:profiles_report_changelist')}?status__exact={Report.OPEN}")
    return items


@staff_required
def home(request):
    user = request.user
    props = {'firstName': user.first_name, 'attention': _attention(user), 'events': None, 'categories': []}
    if _may_open(user, Events):
        today = timezone.localdate()
        upcoming = _events().filter(_ends_from(today), is_published=True).order_by('event_date', 'pk')
        surveys = []
        recent = EventSetup.objects.filter(
            event__is_published=True, accepts_registrations=True, issues_certificates=True,
            event_type__survey_window_hours__isnull=False, event__event_date__gte=today - timedelta(days=40),
        ).select_related('event', 'event_type')
        for setup in recent:
            if setup.has_survey_window and setup.activity_available:
                confirmed = setup.event.registrations.filter(status=EventRegistration.CONFIRMED)
                surveys.append({
                    'title': setup.title, 'url': reverse('staff:event_edit', args=[setup.event_id]),
                    'closes': setup.activity_deadline, 'answered': confirmed.filter(response__isnull=False).count(),
                    'registered': confirmed.count(),
                })
        drafts = _events().filter(is_published=False).order_by('-updated_at')
        props['events'] = {
            'upcoming': [_event_row(e, user) for e in upcoming[:5]], 'upcomingCount': upcoming.count(),
            'drafts': [_event_row(e, user) for e in drafts[:4]], 'draftCount': drafts.count(), 'surveys': surveys,
            'newRegistrations': EventRegistration.objects.filter(
                status=EventRegistration.CONFIRMED, created_at__gte=timezone.now() - timedelta(days=7)).count(),
            'url': reverse('staff:events'),
        }
    if _may_edit_events(user, 'add'):
        props['categories'] = [
            {**ser.event_category(t), 'url': f"{reverse('staff:event_new')}?category={t.slug}"}
            for t in EventType.objects.filter(is_active=True)]
    return _page(request, 'Desk/Home', props, 'Staff dashboard')
