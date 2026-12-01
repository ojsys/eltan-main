from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db.models import Max
from PIL import Image

from profiles.services import shrink_image

from .models import DISPLAY_SIZE, THUMBNAIL_SIZE, Photo

IMAGE_EXTENSIONS = ['jpg', 'jpeg', 'png', 'webp']
MAX_UPLOAD_BYTES = 15 * 1024 * 1024


def check_upload(upload):
    """Raise ValidationError unless this is a JPEG, PNG or WebP image of a sensible size."""
    FileExtensionValidator(IMAGE_EXTENSIONS)(upload)
    if upload.size > MAX_UPLOAD_BYTES:
        raise ValidationError(f'{upload.name} is larger than 15 MB.')
    try:
        with Image.open(upload) as image:
            image.verify()
    except Exception as exc:                             # noqa: BLE001
        raise ValidationError(f'{upload.name} is not an image we can read.') from exc
    upload.seek(0)


def add_photo(album, upload, *, by=None, caption=''):
    """Check, resize and store one uploaded photo at the end of the album (GA-4)."""
    check_upload(upload)
    display_name, display = shrink_image(upload, DISPLAY_SIZE, quality=84)
    upload.seek(0)
    _, thumb = shrink_image(upload, THUMBNAIL_SIZE, quality=78)
    last = album.photos.aggregate(last=Max('order'))['last']
    photo = Photo(album=album, caption=caption, uploaded_by=by, order=(last or 0) + 1)
    photo.image.save(display_name, display, save=False)
    photo.thumbnail.save(display_name, thumb, save=False)
    photo.save()
    return photo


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
