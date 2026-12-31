"""Load a prepared pack of photos: one album, and optionally some home page slides.

    python manage.py load_event_photos ~/conference-photos.zip --conference 3

The pack is a zip holding the pictures and a manifest.json:

    {"album": {"title": "...", "date": "2026-09-01", "description": "...", "conference_start": "2026-09-01"},
     "photos": [{"file": "photos/a.jpg", "caption": "..."}],
     "slides": [{"file": "slides/b.jpg", "title": "..."}]}

The first photo is the cover. Everything goes in or nothing does, and a pack is
not loaded twice. Day to day, albums and slides are added on the staff dashboard.
"""

import json
import zipfile
from datetime import date

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Max

from core.models_cms import HeroSlide
from gallery.images import MAX_UPLOAD_MB, check_upload
from gallery.models import Album
from gallery.services import add_photo
from membership.models import EltanConference


class Command(BaseCommand):
    help = 'Load a zip of event photos as a published album, with any home page slides it holds.'

    def add_arguments(self, parser):
        parser.add_argument('pack', help='The zip file.')
        parser.add_argument('--conference', type=int,
                            help="The conference's number, as in /conference/3/. Found by its start date if left out.")

    def handle(self, *args, pack, conference, **options):
        try:
            with zipfile.ZipFile(pack) as archive:
                manifest = json.loads(archive.read('manifest.json'))
                self._load(archive, manifest, conference)
        except (OSError, zipfile.BadZipFile, KeyError, ValueError) as exc:
            raise CommandError(f'This pack cannot be read: {exc}') from exc

    def _load(self, archive, manifest, conference_id):
        details = manifest['album']
        conference = self._conference(conference_id, details.get('conference_start'))
        if Album.objects.filter(title=details['title']).exists():
            raise CommandError(f"There is already an album called \"{details['title']}\". Nothing was changed.")
        stored = []
        try:
            with transaction.atomic():
                album = Album.objects.create(
                    title=details['title'], date=date.fromisoformat(details['date']),
                    description=details.get('description', ''), conference=conference, is_published=True)
                for item in manifest['photos']:
                    photo = add_photo(album, self._picture(archive, item['file']), caption=item.get('caption', ''))
                    stored += [photo.image, photo.thumbnail]
                last = HeroSlide.objects.aggregate(last=Max('order'))['last'] or 0
                for order, item in enumerate(manifest.get('slides', []), last + 1):
                    slide = HeroSlide(title=item.get('title', ''), order=order,
                                      image=self._picture(archive, item['file']),
                                      cta_text='See the photos', cta_link=album.get_absolute_url())
                    slide.save()
                    stored.append(slide.image)
        except BaseException as exc:
            for field in stored:                    # the rows are rolled back; take their files too
                field.storage.delete(field.name)
            if isinstance(exc, ValidationError):
                raise CommandError(' '.join(exc.messages)) from exc
            raise
        self.stdout.write(self.style.SUCCESS(
            f"Loaded {len(manifest['photos'])} photos into {album.get_absolute_url()}"
            f"{f' for {conference}' if conference else ''}, and {len(manifest.get('slides', []))} home page slides."))

    def _conference(self, pk, start):
        if pk is None and not start:
            return None
        found = EltanConference.objects.filter(**({'pk': pk} if pk is not None else {'start_date': start}))
        if len(found) != 1:
            raise CommandError('Could not tell which conference these photos are from. Open its page on the site and '
                               'pass the number in its address, for example --conference 3.')
        return found[0]

    def _picture(self, archive, name):
        if archive.getinfo(name).file_size > MAX_UPLOAD_MB * 1024 * 1024:
            raise ValidationError(f'{name} is larger than {MAX_UPLOAD_MB} MB.')
        picture = ContentFile(archive.read(name), name=name.rsplit('/', 1)[-1])
        check_upload(picture)
        return picture
