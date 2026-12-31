"""The gallery's picture resizer: whatever is uploaded, what is kept is light.

Each picture is turned upright, scaled down, and re-encoded as a JPEG that fits
a file-size budget: quality is lowered a step at a time, and only if that is not
enough are the dimensions reduced further. Metadata, including where a phone
took the photo, is dropped.
"""

import io

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from PIL import Image, ImageOps

DISPLAY_SIZE, DISPLAY_BYTES = 1600, 400 * 1024        # the full-screen viewer
THUMBNAIL_SIZE, THUMBNAIL_BYTES = 640, 60 * 1024      # the album grid
SLIDE_SIZE, SLIDE_BYTES = 1280, 250 * 1024            # the home page slider

EXTENSIONS = ('jpg', 'jpeg', 'png', 'webp')
MAX_UPLOAD_MB = 15
MAX_PIXELS = 60_000_000                               # decoding more than this could exhaust the server

_QUALITIES = (82, 74, 66, 58)
_SMALLEST = 320


def check_upload(upload):
    """Raise ValidationError unless this is a JPEG, PNG or WebP picture of a sensible size."""
    name = upload.name or ''
    if '.' not in name or name.rsplit('.', 1)[1].lower() not in EXTENSIONS:
        raise ValidationError(f'{name} is not a JPEG, PNG or WebP picture.')
    if upload.size > MAX_UPLOAD_MB * 1024 * 1024:
        raise ValidationError(f'{name} is larger than {MAX_UPLOAD_MB} MB.')
    try:
        with Image.open(upload, formats=('JPEG', 'PNG', 'WEBP')) as image:
            width, height = image.size
            image.verify()
    except Exception as exc:                             # noqa: BLE001
        raise ValidationError(f'{name} is not a picture we can read.') from exc
    if width * height > MAX_PIXELS:
        raise ValidationError(f'{name} has too many pixels ({width} by {height}). Save a smaller copy and try again.')
    upload.seek(0)


def _flat(image):
    """An RGB copy, with anything see-through on white."""
    if image.mode in ('RGBA', 'LA', 'PA', 'P'):
        image = image.convert('RGBA')
        page = Image.new('RGB', image.size, 'white')
        page.paste(image, mask=image.getchannel('A'))
        return page
    return image.convert('RGB')


def _encode(image, max_bytes, profile=None):
    while True:
        for quality in _QUALITIES:
            out = io.BytesIO()
            image.save(out, 'JPEG', quality=quality, optimize=True, progressive=True, icc_profile=profile)
            if out.tell() <= max_bytes:
                return out.getvalue()
        if max(image.size) <= _SMALLEST:
            return out.getvalue()
        image = image.resize([max(1, round(side * 0.85)) for side in image.size], Image.LANCZOS)


def _open_upright(upload, side):
    """(picture, colour profile): upright, flat, and no longer than `side`."""
    try:
        with Image.open(upload) as image:
            profile = image.info.get('icc_profile') if image.mode == 'RGB' else None
            if image.mode in ('P', 'PA', 'LA', 'RGBA'):
                image = ImageOps.exif_transpose(image)
                image = _flat(image)
            # Before turning it upright: a large JPEG is then decoded at a reduced size.
            image.thumbnail((side, side), Image.LANCZOS)
            return _flat(ImageOps.exif_transpose(image)), profile
    except (OSError, ValueError, SyntaxError) as exc:
        raise ValidationError(f'{upload.name} is damaged or incomplete.') from exc


def _jpeg_name(upload):
    stem = upload.name.rsplit('/', 1)[-1].rsplit('.', 1)[0][:40] or 'photo'
    return f'{stem}.jpg'


def lighten(upload):
    """(filename, display ContentFile, thumbnail ContentFile) for a picture that passed check_upload."""
    image, profile = _open_upright(upload, DISPLAY_SIZE)
    display = _encode(image, DISPLAY_BYTES, profile)
    image.thumbnail((THUMBNAIL_SIZE, THUMBNAIL_SIZE), Image.LANCZOS)
    return _jpeg_name(upload), ContentFile(display), ContentFile(_encode(image, THUMBNAIL_BYTES, profile))


def lighten_slide(upload):
    """(filename, ContentFile) for a home page slide."""
    image, profile = _open_upright(upload, SLIDE_SIZE)
    return _jpeg_name(upload), ContentFile(_encode(image, SLIDE_BYTES, profile))


def limits():
    """For the upload page, which shrinks pictures before sending them."""
    return {'maxMb': MAX_UPLOAD_MB, 'side': DISPLAY_SIZE, 'keptKb': DISPLAY_BYTES // 1024}
