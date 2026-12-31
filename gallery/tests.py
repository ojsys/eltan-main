import io
import json
import os
import shutil
import tempfile
import zipfile
from datetime import date

from django.conf import settings
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from account.models import CustomUser
from core.models_cms import HeroSlide
from events.models import EventSetup, EventType
from membership.models import EltanConference, Events

from . import services
from .images import DISPLAY_BYTES, DISPLAY_SIZE, MAX_UPLOAD_MB, SLIDE_BYTES, SLIDE_SIZE, THUMBNAIL_BYTES, THUMBNAIL_SIZE
from .models import Album, Photo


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


def as_upload(image, kind, name='photo.jpg', **options):
    buffer = io.BytesIO()
    image.save(buffer, kind, **options)
    return SimpleUploadedFile(name, buffer.getvalue())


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
        self.assertEqual((photo.width, photo.height), (DISPLAY_SIZE, 1200))
        self.assertEqual(max(photo.thumb_width, photo.thumb_height), THUMBNAIL_SIZE)
        with Image.open(photo.image.path) as stored:
            self.assertFalse(stored.getexif())
        self.assertLess(os.path.getsize(photo.thumbnail.path), 60_000)

    def test_the_busiest_photo_is_kept_within_the_size_limits(self):
        noise = Image.frombytes('RGB', (3000, 2000), os.urandom(3000 * 2000 * 3))
        photo = services.add_photo(self.album, as_upload(noise, 'JPEG', quality=60))
        self.assertLessEqual(photo.image.size, DISPLAY_BYTES)
        self.assertLessEqual(photo.thumbnail.size, THUMBNAIL_BYTES)
        self.assertAlmostEqual(photo.width / photo.height, 1.5, places=1)

    def test_a_small_photo_is_not_enlarged(self):
        photo = services.add_photo(self.album, jpeg(size=(500, 300)))
        self.assertEqual((photo.width, photo.height), (500, 300))

    def test_a_sideways_phone_photo_is_turned_upright(self):
        exif = Image.Exif()
        exif[0x0112] = 6                       # Orientation: rotate 90 degrees
        sideways = Image.new('RGB', (4000, 3000), 'red')
        sideways.paste('blue', (0, 0, 2000, 3000))
        photo = services.add_photo(self.album, as_upload(sideways, 'JPEG', exif=exif.tobytes()))
        self.assertEqual((photo.width, photo.height), (1200, 1600))
        with Image.open(photo.image.path) as stored:
            self.assertGreater(stored.getpixel((600, 100))[2], 200)       # blue is on top
            self.assertGreater(stored.getpixel((600, 1500))[0], 200)
            self.assertFalse(stored.getexif())

    def test_every_kind_of_picture_becomes_a_jpeg_on_white(self):
        pictures = [
            as_upload(Image.new('RGBA', (900, 600), (0, 0, 0, 0)), 'PNG', 'clear.png'),
            as_upload(Image.new('RGBA', (900, 600), (0, 0, 0, 0)).convert('P'), 'PNG', 'palette.png', transparency=0),
            as_upload(Image.new('RGBA', (900, 600), (0, 0, 0, 0)), 'WEBP', 'clear.webp'),
            as_upload(Image.new('L', (900, 600), 255), 'JPEG', 'grey.JPG'),
            as_upload(Image.new('CMYK', (900, 600), (0, 0, 0, 0)), 'JPEG', 'print.jpeg'),
        ]
        for upload in pictures:
            with self.subTest(upload.name):
                photo = services.add_photo(self.album, upload)
                with Image.open(photo.image.path) as stored:
                    self.assertEqual((stored.format, stored.mode, stored.size), ('JPEG', 'RGB', (900, 600)))
                    self.assertGreater(min(stored.getpixel((5, 5))), 245)

    def test_what_is_refused_is_named(self):
        whole = jpeg('cut.jpg').read()
        big = jpeg('big.jpg', (80, 60))
        big.size = MAX_UPLOAD_MB * 1024 * 1024 + 1
        for upload, reason in [
            (SimpleUploadedFile('cut.jpg', whole[:len(whole) // 2]), 'cut.jpg is damaged'),
            (big, 'big.jpg is larger than 15 MB'),
            (SimpleUploadedFile('phone.heic', b'x'), 'phone.heic is not a JPEG'),
            (as_upload(Image.new('1', (9000, 7000)), 'PNG', 'huge.png'), 'huge.png has too many pixels'),
        ]:
            with self.subTest(upload.name), self.assertRaisesMessage(ValidationError, reason):
                services.add_photo(self.album, upload)
        self.assertFalse(self.album.photos.exists())

    def test_photos_are_appended_in_order(self):
        first = services.add_photo(self.album, jpeg('a.jpg', (800, 600)))
        second = services.add_photo(self.album, jpeg('b.jpg', (800, 600)))
        self.assertEqual(list(self.album.photos.all()), [first, second])

    def test_not_an_image_is_refused(self):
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
        self.assertRedirects(response, reverse('gallery:manage', args=[self.album.slug]), target_status_code=302)
        self.assertEqual(self.album.photos.count(), 2)

    def test_members_cannot_upload_or_manage(self):
        member = CustomUser.objects.create_user(email='m@example.com', password='pw-for-tests-only')
        self.client.force_login(member)
        self.assertEqual(self.client.post(reverse('gallery:upload', args=[self.album.slug]), {}).status_code, 403)
        self.assertEqual(self.client.get(reverse('gallery:manage', args=[self.album.slug])).status_code, 403)


class ManagePageTests(GalleryTestCase):
    def test_staff_are_sent_to_the_staff_desk(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse('gallery:manage', args=[self.album.slug]))
        self.assertRedirects(response, reverse('staff:album_edit', args=[self.album.pk]))

    def test_a_manager_without_a_staff_account_keeps_the_page_here(self):
        self.manager.is_staff = False
        self.manager.save()
        self.client.force_login(self.manager)
        page = reverse('gallery:manage', args=[self.album.slug])
        self.assertEqual(self.client.get(page).inertia['component'], 'Gallery/Manage')
        index = self.client.get(reverse('gallery:index')).inertia['props']
        self.assertIsNone(index['newUrl'])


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


class ShowcaseTests(GalleryTestCase):
    """Albums on the home page and on their conference's page."""

    def setUp(self):
        super().setUp()
        today = date(2026, 9, 1)
        self.conference = EltanConference.objects.create(
            title='15th National Conference', theme='Frontiers', description='x', venue='Abeokuta', start_date=today,
            end_date=date(2026, 9, 4), registration_start=today, registration_end=today, member_fee=1,
            member_early_bird_fee=1, non_member_fee=1, non_member_early_bird_fee=1)

    def gallery_on(self, name, *args):
        return self.client.get(reverse(name, args=args)).inertia['props']['gallery']

    def test_the_newest_published_album_with_photos_is_on_the_home_page(self):
        self.assertIsNone(self.gallery_on('home'))
        services.add_photo(self.album, jpeg())
        newer = Album.objects.create(title='Newer', date=date(2026, 9, 1))
        first, second = services.add_photo(newer, jpeg('a.jpg')), services.add_photo(newer, jpeg('b.jpg'))
        self.assertEqual(self.gallery_on('home')['title'], self.album.title)          # the newer one is hidden
        newer.is_published, newer.cover = True, second
        newer.save()
        shown = self.gallery_on('home')
        self.assertEqual([p['id'] for p in shown['photos']], [second.pk, first.pk])    # the cover leads
        self.assertEqual(shown['photos'][0]['url'], second.get_absolute_url())
        self.assertEqual([a['title'] for a in shown['others']], [self.album.title])
        listed = self.client.get(reverse('gallery:index')).inertia['props']['albums']
        self.assertEqual([a['title'] for a in listed], ['Newer', self.album.title])

    def test_a_conference_page_shows_only_its_own_album(self):
        services.add_photo(self.album, jpeg())
        self.assertIsNone(self.gallery_on('conference_detail', self.conference.pk))
        self.album.conference = self.conference
        self.album.save()
        self.assertEqual(self.gallery_on('conference_detail', self.conference.pk)['count'], 1)

    def pack(self, **changes):
        manifest = {
            'album': {'title': 'Abeokuta', 'date': '2026-09-01', 'conference_start': '2026-09-01'},
            'photos': [{'file': 'photos/a.jpg', 'caption': 'At the gate'}, {'file': 'photos/b.jpg'}],
            'slides': [{'file': 'slides/c.jpg', 'title': 'In session'}], **changes}
        path = os.path.join(settings.MEDIA_ROOT, 'pack.zip')
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr('manifest.json', json.dumps(manifest))
            for name in ('photos/a.jpg', 'photos/b.jpg', 'slides/c.jpg'):
                archive.writestr(name, jpeg().read())
            archive.writestr('photos/bad.jpg', b'not a picture')
        return path

    def stored(self):
        return [name for _, _, names in os.walk(settings.MEDIA_ROOT) for name in names if name != 'pack.zip']

    def test_a_pack_fills_the_album_and_the_slider_once(self):
        HeroSlide.objects.create(title='Welcome', image='homepage_slides/old.jpg')
        path = self.pack()
        call_command('load_event_photos', path, stdout=io.StringIO())
        album = Album.objects.get(title='Abeokuta')
        self.assertEqual((album.conference, album.category.slug, album.is_published), (self.conference, 'conference', True))
        self.assertEqual([p.caption for p in album.photos.all()], ['At the gate', ''])
        self.assertEqual([s.title for s in HeroSlide.objects.order_by('order')], ['Welcome', 'In session'])
        self.assertEqual(HeroSlide.objects.get(title='In session').cta_link, album.get_absolute_url())
        with self.assertRaisesMessage(CommandError, 'already an album'):
            call_command('load_event_photos', path)
        self.assertEqual(HeroSlide.objects.count(), 2)

    def test_a_pack_that_fails_part_way_leaves_nothing(self):
        path = self.pack(photos=[{'file': 'photos/a.jpg'}, {'file': 'photos/bad.jpg'}])
        with self.assertRaisesMessage(CommandError, 'bad.jpg'):
            call_command('load_event_photos', path)
        self.assertFalse(Album.objects.filter(title='Abeokuta').exists())
        self.assertEqual(self.stored(), [])

    def test_an_unknown_conference_stops_the_load(self):
        with self.assertRaisesMessage(CommandError, '--conference'):
            call_command('load_event_photos', self.pack(), conference=999)
        self.assertFalse(Album.objects.filter(title='Abeokuta').exists())

    def test_a_slide_is_stored_light_and_without_metadata(self):
        slide = HeroSlide.objects.create(title='Big', image=jpeg())
        with Image.open(slide.image.path) as kept:
            self.assertEqual(max(kept.size), SLIDE_SIZE)
            self.assertFalse(kept.getexif())
        self.assertLessEqual(slide.image.size, SLIDE_BYTES)
        name = slide.image.name
        slide.title = 'Renamed'
        slide.save()
        self.assertEqual(slide.image.name, name)
