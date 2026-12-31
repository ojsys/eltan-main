from django.db.models import Count, Max

from .images import check_upload, lighten
from .models import Album, Photo


def add_photo(album, upload, *, by=None, caption=''):
    """Check, resize and store one uploaded photo at the end of the album (GA-4)."""
    check_upload(upload)
    name, display, thumb = lighten(upload)
    last = album.photos.aggregate(last=Max('order'))['last']
    photo = Photo(album=album, caption=caption, uploaded_by=by, order=(last or 0) + 1)
    photo.image.save(name, display, save=False)
    photo.thumbnail.save(name, thumb, save=False)
    photo.save()
    return photo


def showcase(*, conference=None, photos=8, more=0):
    """The newest album on the site, or a conference's, with its first photos, for other pages to show.

    `more` adds that many of the next newest albums as covers. None when there is nothing to show.
    """
    from .views import _thumb, photo_props

    albums = Album.objects.filter(is_published=True).annotate(photo_count=Count('photos')).filter(photo_count__gt=0)
    if conference is not None:
        albums = albums.filter(conference=conference)
    albums = list(albums.select_related('cover').order_by('-date', '-pk')[:1 + more])
    if not albums:
        return None
    album, *others = albums
    shown = list(album.photos.select_related('album')[:photos])
    if album.cover_id and album.cover.album_id == album.pk:         # the cover leads
        album.cover.album = album
        shown = ([album.cover] + [photo for photo in shown if photo.pk != album.cover_id])[:photos]
    return {
        'title': album.title, 'url': album.get_absolute_url(), 'date': album.date, 'count': album.photo_count,
        'description': album.description,
        'photos': [{**photo_props(photo), 'url': photo.get_absolute_url()} for photo in shown],
        'others': [{'title': other.title, 'url': other.get_absolute_url(), 'date': other.date,
                    'count': other.photo_count, 'cover': _thumb(other.cover_photo)} for other in others],
    }


def arrange_from_post(album, post):
    """Apply what the photo editor (components/PhotoManager.jsx) sends."""
    def ids(name):
        return [int(v) for v in post.getlist(name) if v.isdecimal()]

    captions = {int(key[8:]): value.strip() for key, value in post.items()
                if key.startswith('caption-') and key[8:].isdecimal()}
    arrange(album, ids('order'), captions, next(iter(ids('cover')), None), ids('delete'))


def arrange(album, order, captions, cover_id, delete_ids):
    """Apply the manage page in one go: order, captions, cover, deletions (GA-5)."""
    photos = {photo.pk: photo for photo in album.photos.all()}
    for pk in delete_ids:
        photo = photos.pop(pk, None)
        if photo:
            photo.delete()
    position = 0
    for pk in order + [pk for pk in photos if pk not in order]:
        photo = photos.get(pk)
        if photo is None:
            continue
        position += 1
        caption = captions.get(pk, photo.caption)[:300]
        if photo.order != position or photo.caption != caption:
            photo.order, photo.caption = position, caption
            photo.save(update_fields=['order', 'caption'])
    album.cover_id = cover_id if cover_id in photos else None
    album.save(update_fields=['cover', 'updated_at'])
