from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.core.exceptions import ValidationError
from django.db.models import Count
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_POST

from events.models import EventType

from . import images, services
from .models import Album

MANAGE_PERMISSION = 'gallery.change_album'


def manage_url(album, user):
    """Staff look after albums on the staff desk; the page here is for managers without a staff account."""
    if not user.has_perm(MANAGE_PERMISSION):
        return None
    return reverse('staff:album_edit', args=[album.pk]) if user.is_staff else reverse('gallery:manage', args=[album.slug])


def _albums_for(user):
    albums = Album.objects.annotate(photo_count=Count('photos')).select_related('cover', 'category').order_by(
        '-date', '-pk')
    if user.has_perm(MANAGE_PERMISSION):
        return albums
    return albums.filter(is_published=True, photo_count__gt=0)


def index(request):
    """All albums, filterable by event type and year (GA-1, story 1)."""
    albums = _albums_for(request.user)
    chosen_type = request.GET.get('type', '')
    chosen_year = request.GET.get('year', '')
    if chosen_type:
        albums = albums.filter(category__slug=chosen_type)
    if chosen_year.isdigit():
        albums = albums.filter(date__year=int(chosen_year))
    years = sorted(
        {d.year for d in _albums_for(request.user).values_list('date', flat=True)}, reverse=True,
    )
    from frontend.inertia import render_page

    return render_page(request, 'Gallery/Index', {
        'albums': [{
            'title': a.title, 'url': a.get_absolute_url(), 'date': a.date, 'count': a.photo_count,
            'category': a.category.name if a.category_id else '', 'published': a.is_published,
            'cover': _thumb(a.cover_photo),
            'manageUrl': manage_url(a, request.user),
        } for a in albums],
        'types': [{'slug': t.slug, 'name': t.name}
                  for t in EventType.objects.filter(albums__isnull=False).distinct()],
        'years': years,
        'filters': {'type': chosen_type, 'year': chosen_year},
        'newUrl': reverse('staff:album_new') if request.user.is_staff and request.user.has_perm('gallery.add_album') else None,
    }, title='Gallery', description='Photos from ELTAN conferences, workshops and events.')


def _thumb(photo):
    return photo.thumbnail.url if photo and photo.thumbnail else None


def photo_props(photo):
    return {
        'id': photo.pk, 'full': photo.image.url, 'thumb': _thumb(photo) or photo.image.url,
        'width': photo.width or photo.thumb_width, 'height': photo.height or photo.thumb_height,
        'caption': photo.caption, 'alt': photo.alt_text,
    }


def album(request, slug):
    item = get_object_or_404(Album.objects.select_related('event', 'conference', 'category'), slug=slug)
    can_manage = request.user.has_perm(MANAGE_PERMISSION)
    if not item.is_published and not can_manage:
        raise Http404('No such album.')
    photos = list(item.photos.all())
    cover = item.cover_photo
    from frontend.inertia import render_page

    description = item.description[:150] if item.description else (
        f'{len(photos)} photos from {item.title}, {item.date:%B %Y}.')
    return render_page(request, 'Gallery/Album', {
        'album': {
            'title': item.title, 'date': item.date, 'description': item.description,
            'category': item.category.name if item.category_id else '', 'published': item.is_published,
            'layout': item.layout, 'columns': item.columns, 'showCaptions': item.show_captions,
            'event': {'title': item.event.event_title if hasattr(item.event, 'event_title') else str(item.event),
                      'url': reverse('events:detail', args=[item.event.pk])}
            if item.event_id and getattr(item.event, 'is_published', False)
            else {'title': item.conference.title, 'url': reverse('conference_detail', args=[item.conference.pk])}
            if item.conference_id else None,
        },
        'photos': [photo_props(photo) for photo in photos],
        'manageUrl': manage_url(item, request.user),
        'indexUrl': reverse('gallery:index'),
    }, title=f'{item.title} — Gallery', description=description,
        image=request.build_absolute_uri(cover.image.url) if cover and item.is_published else None,
        canonical=request.build_absolute_uri(item.get_absolute_url()) if item.is_published else None,
        noindex=not item.is_published)


@permission_required(MANAGE_PERMISSION, raise_exception=True)
def manage(request, slug):
    """Upload, caption, reorder, set the cover and delete (GA-4, GA-5)."""
    item = get_object_or_404(Album, slug=slug)
    if request.method == 'POST':
        services.arrange_from_post(item, request.POST)
        if 'publish' in request.POST:
            item.is_published = request.POST['publish'] == '1'
            item.save(update_fields=['is_published', 'updated_at'])
        messages.success(request, 'Album saved.')
        return redirect('gallery:manage', slug=item.slug)
    if request.user.is_staff:
        return redirect(manage_url(item, request.user))
    from frontend.inertia import render_page

    return render_page(request, 'Gallery/Manage', {
        'album': {'title': item.title, 'published': item.is_published, 'coverId': item.cover_id,
                  'url': item.get_absolute_url(), 'saved': item.updated_at},
        'photos': [photo_props(photo) for photo in item.photos.all()],
        'urls': {'save': reverse('gallery:manage', args=[item.slug]), 'upload': reverse('gallery:upload', args=[item.slug]),
                 'index': reverse('gallery:index')},
        'limits': images.limits(),
    }, title=f'Manage {item.title}', noindex=True)


@require_POST
@permission_required(MANAGE_PERMISSION, raise_exception=True)
def upload(request, slug):
    """Accept one or more photos. The manage page sends them one per request, for progress."""
    item = get_object_or_404(Album, slug=slug)
    added, errors = [], []
    for upload_file in request.FILES.getlist('images'):
        try:
            photo = services.add_photo(item, upload_file, by=request.user)
        except ValidationError as exc:
            errors.extend(exc.messages)
        else:
            added.append({**photo_props(photo), 'bytes': photo.image.size + photo.thumbnail.size})
    if request.headers.get('Accept', '').startswith('application/json'):
        return JsonResponse({'added': added, 'errors': errors}, status=200 if added or not errors else 400)
    if added:
        messages.success(request, f'{len(added)} photo(s) added.')
    for error in errors:
        messages.error(request, error)
    return redirect('gallery:manage', slug=item.slug)
