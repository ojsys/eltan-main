import io
import os
import shutil
import tempfile
from datetime import date

from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from account.models import CustomUser
from events.models import EventSetup, EventType
from membership.models import Events

from . import services
from .models import DISPLAY_SIZE, THUMBNAIL_SIZE, Album, Photo


def jpeg(name='photo.jpg', size=(4000, 3000), exif=True):
    buffer = io.BytesIO()
    image = Image.new('RGB', size, (190, 110, 40))
    extra = {}
    if exif:
        data = Image.Exif()
        data[0x0110] = 'Phone camera'          # Model
        extra['exif'] = data.tobytes()
    image.save(buffer, format='JPEG', **extra)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/jpeg')


class GalleryTestCase(TestCase):
    def setUp(self):
        media = tempfile.mkdtemp(prefix='eltan-gallery-tests-')
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)
        self.event = Events.objects.create(
            event_title='Annual Conference 2026', event_date=date(2026, 6, 10), event_location='Abuja', event_desc='x',
        )
        EventSetup.objects.create(event=self.event, event_type=EventType.objects.get(slug='conference'))
        self.album = Album.objects.create(title='Annual Conference 2026', event=self.event, date=date(2026, 6, 10),
                                          is_published=True)
        self.manager = CustomUser.objects.create_user(
            email='manager@example.com', password='pw-for-tests-only', first_name='E', last_name='M', is_staff=True,
        )
        self.manager.groups.add(Group.objects.get(name='Event managers'))


class AlbumModelTests(GalleryTestCase):
    def test_slug_and_category_come_from_the_title_and_event(self):
        self.assertEqual(self.album.slug, 'annual-conference-2026')
        self.assertEqual(self.album.category.slug, 'conference')
        second = Album.objects.create(title='Annual Conference 2026')
        self.assertEqual(second.slug, 'annual-conference-2026-2')


class UploadTests(GalleryTestCase):
    """GA-4: resized, thumbnailed, compressed, checked."""

    def test_a_photo_is_resized_thumbnailed_and_stripped(self):
        photo = services.add_photo(self.album, jpeg(), by=self.manager)
        self.assertEqual((photo.width, photo.height), (DISPLAY_SIZE, 1500))
        self.assertEqual(max(photo.thumb_width, photo.thumb_height), THUMBNAIL_SIZE)
        with Image.open(photo.image.path) as stored:
            self.assertFalse(stored.getexif())
        self.assertLess(os.path.getsize(photo.thumbnail.path), 60_000)

    def test_photos_are_appended_in_order(self):
        first = services.add_photo(self.album, jpeg('a.jpg', (800, 600)))
        second = services.add_photo(self.album, jpeg('b.jpg', (800, 600)))
        self.assertEqual(list(self.album.photos.all()), [first, second])

    def test_not_an_image_is_refused(self):
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            services.add_photo(self.album, SimpleUploadedFile('x.jpg', b'nope', content_type='image/jpeg'))
        with self.assertRaises(ValidationError):
            services.add_photo(self.album, SimpleUploadedFile('x.gif', b'GIF89a', content_type='image/gif'))

    def test_the_upload_endpoint_answers_json_one_file_at_a_time(self):
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse('gallery:upload', args=[self.album.slug]), {'images': [jpeg()]}, HTTP_ACCEPT='application/json',
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(len(body['added']), 1)
        self.assertEqual(body['errors'], [])

    def test_bulk_upload_without_javascript(self):
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse('gallery:upload', args=[self.album.slug]),
            {'images': [jpeg('a.jpg', (800, 600)), jpeg('b.jpg', (800, 600)),
                        SimpleUploadedFile('c.jpg', b'bad', content_type='image/jpeg')]},
        )
        self.assertRedirects(response, reverse('gallery:manage', args=[self.album.slug]))
        self.assertEqual(self.album.photos.count(), 2)

    def test_members_cannot_upload_or_manage(self):
        member = CustomUser.objects.create_user(email='m@example.com', password='pw-for-tests-only')
        self.client.force_login(member)
        self.assertEqual(self.client.post(reverse('gallery:upload', args=[self.album.slug]), {}).status_code, 403)
        self.assertEqual(self.client.get(reverse('gallery:manage', args=[self.album.slug])).status_code, 403)


class ArrangeTests(GalleryTestCase):
    """GA-5: reorder, captions, cover, delete — and the files go with the row."""

    def setUp(self):
        super().setUp()
        self.a, self.b, self.c = (services.add_photo(self.album, jpeg(f'{n}.jpg', (800, 600))) for n in 'abc')

    def test_one_save_applies_everything(self):
        self.client.force_login(self.manager)
        deleted_path = self.b.image.path
        self.client.post(reverse('gallery:manage', args=[self.album.slug]), {
            'order': [self.c.pk, self.b.pk, self.a.pk],
            f'caption-{self.c.pk}': 'Opening plenary',
            'cover': self.c.pk,
            'delete': [self.b.pk],
        })
        self.album.refresh_from_db()
        self.assertEqual(list(self.album.photos.values_list('pk', flat=True)), [self.c.pk, self.a.pk])
        self.assertEqual(Photo.objects.get(pk=self.c.pk).caption, 'Opening plenary')
        self.assertEqual(self.album.cover_id, self.c.pk)
        self.assertFalse(os.path.exists(deleted_path))

    def test_deleting_an_album_removes_its_files(self):
        path = self.a.thumbnail.path
        self.album.delete()
        self.assertFalse(os.path.exists(path))

    def test_publish_from_the_manage_page(self):
        self.album.is_published = False
        self.album.save()
        self.client.force_login(self.manager)
        self.client.post(reverse('gallery:manage', args=[self.album.slug]), {'publish': '1'})
        self.album.refresh_from_db()
        self.assertTrue(self.album.is_published)


class PublicPagesTests(GalleryTestCase):
    """GA-1, GA-2, GA-3, GA-7, GA-8."""

    def setUp(self):
        super().setUp()
        self.photo = services.add_photo(self.album, jpeg('a.jpg', (1200, 800)), caption='Keynote address')
        self.draft = Album.objects.create(title='Draft album', is_published=False, date=date(2025, 3, 1))
        services.add_photo(self.draft, jpeg('d.jpg', (800, 600)))
        Album.objects.create(title='Empty published album', is_published=True)

    def test_the_gallery_lists_published_albums_with_photos(self):
        response = self.client.get(reverse('gallery:index'))
        self.assertEqual([a['title'] for a in response.inertia['props']['albums']], ['Annual Conference 2026'])

    def test_filter_by_type_and_year(self):
        index = reverse('gallery:index')
        self.assertEqual(len(self.client.get(index, {'type': 'conference'}).inertia['props']['albums']), 1)
        self.assertEqual(len(self.client.get(index, {'type': 'webinar'}).inertia['props']['albums']), 0)
        self.assertEqual(len(self.client.get(index, {'year': '2026'}).inertia['props']['albums']), 1)
        self.assertEqual(len(self.client.get(index, {'year': '2024'}).inertia['props']['albums']), 0)

    def test_the_album_page_links_each_thumbnail_to_its_photo_for_the_viewer(self):
        page = self.client.get(self.album.get_absolute_url())
        photo = page.inertia['props']['photos'][0]
        self.assertEqual(photo['full'], self.photo.image.url)
        self.assertEqual(photo['thumb'], self.photo.thumbnail.url)
        self.assertEqual(photo['alt'], 'Keynote address')
        self.assertEqual(photo['width'] / photo['height'], 1.5)

    def test_drafts_are_staff_only(self):
        self.assertEqual(self.client.get(self.draft.get_absolute_url()).status_code, 404)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(self.draft.get_absolute_url()).status_code, 200)

    def test_the_event_page_shows_its_album(self):
        page = self.client.get(reverse('events:detail', args=[self.event.pk]))
        self.assertContains(page, self.photo.thumbnail.url)
        self.assertContains(page, f'#photo-{self.photo.pk}')

    def test_a_photo_link_is_a_deep_link_into_the_viewer(self):
        self.assertEqual(self.photo.get_absolute_url(), f'/gallery/annual-conference-2026/#photo-{self.photo.pk}')

    def test_the_grid_layout_and_captions_setting(self):
        self.album.layout = Album.GRID
        self.album.show_captions = True
        self.album.save()
        page = self.client.get(self.album.get_absolute_url())
        album = page.inertia['props']['album']
        self.assertEqual(album['layout'], Album.GRID)
        self.assertTrue(album['showCaptions'])
        self.assertEqual(page.inertia['props']['photos'][0]['caption'], 'Keynote address')


class AdminTests(GalleryTestCase):
    def test_an_event_manager_can_create_an_album_in_the_admin(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse('admin:gallery_album_add'))
        self.assertEqual(response.status_code, 200)
