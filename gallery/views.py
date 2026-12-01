from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.core.exceptions import ValidationError
from django.db.models import Count
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from events.models import EventType

from . import services
from .models import Album

MANAGE_PERMISSION = 'gallery.change_album'


def _albums_for(user):
    albums = Album.objects.annotate(photo_count=Count('photos')).select_related('cover', 'category')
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
    return render(request, 'gallery/index.html', {
        'albums': albums,
        'types': EventType.objects.filter(albums__isnull=False).distinct(),
        'years': years,
        'chosen_type': chosen_type,
        'chosen_year': chosen_year,
        'can_manage': request.user.has_perm(MANAGE_PERMISSION),
    })


def album(request, slug):
    item = get_object_or_404(Album.objects.select_related('event', 'category'), slug=slug)
    can_manage = request.user.has_perm(MANAGE_PERMISSION)
    if not item.is_published and not can_manage:
        raise Http404('No such album.')
    photos = list(item.photos.all())
    cover = item.cover_photo
    return render(request, 'gallery/album.html', {
        'album': item, 'photos': photos, 'cover': cover, 'can_manage': can_manage,
        'page_url': request.build_absolute_uri(item.get_absolute_url()),
    })


@permission_required(MANAGE_PERMISSION, raise_exception=True)
def manage(request, slug):
    """Upload, caption, reorder, set the cover and delete (GA-4, GA-5)."""
    item = get_object_or_404(Album, slug=slug)
    if request.method == 'POST':
        def ids(name):
            return [int(v) for v in request.POST.getlist(name) if str(v).isdigit()]

        captions = {
            int(key.split('-', 1)[1]): value.strip()
            for key, value in request.POST.items() if key.startswith('caption-') and key[8:].isdigit()
        }
        cover = request.POST.get('cover', '')
        services.arrange(item, ids('order'), captions, int(cover) if cover.isdigit() else None, ids('delete'))
        if 'publish' in request.POST:
            item.is_published = request.POST['publish'] == '1'
            item.save(update_fields=['is_published', 'updated_at'])
        messages.success(request, 'Album saved.')
        return redirect('gallery:manage', slug=item.slug)
    return render(request, 'gallery/manage.html', {'album': item, 'photos': item.photos.all()})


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
            added.append({'id': photo.pk, 'thumbnail': photo.thumbnail.url})
    if request.headers.get('Accept', '').startswith('application/json'):
        return JsonResponse({'added': added, 'errors': errors}, status=200 if added or not errors else 400)
    if added:
        messages.success(request, f'{len(added)} photo(s) added.')
    for error in errors:
        messages.error(request, error)
    return redirect('gallery:manage', slug=item.slug)
