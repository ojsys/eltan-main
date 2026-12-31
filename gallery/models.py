"""Photo albums, usually one per event (PRD 2027, Feature 3).

Uploads are not stored as they arrive. Each photo is kept as two files made on
upload (images.py): a display image for the full-screen viewer, and a small
thumbnail for the grid, each held to a size in pixels and in bytes. Re-encoding shrinks phone photos
from several megabytes to a few hundred kilobytes, strips their EXIF data
(including where they were taken), and means what is served is always a real
image whatever the upload claimed to be.
"""

from django.conf import settings
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from events.models import EventType
from membership.models import EltanConference, Events


class Album(models.Model):
    GRID = 'grid'
    MASONRY = 'masonry'
    LAYOUT_CHOICES = [(GRID, 'Grid (square tiles)'), (MASONRY, 'Masonry (photos keep their shape)')]

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, help_text='The album address: /gallery/<slug>/.')
    event = models.ForeignKey(
        Events, on_delete=models.SET_NULL, null=True, blank=True, related_name='albums',
        help_text='The event these photos are from. Leave empty for an album not tied to an event.',
    )
    conference = models.ForeignKey(
        EltanConference, on_delete=models.SET_NULL, null=True, blank=True, related_name='albums',
        help_text='The annual conference these photos are from. Its page then shows them.',
    )
    category = models.ForeignKey(
        EventType, on_delete=models.SET_NULL, null=True, blank=True, related_name='albums',
        help_text="Used by the gallery's filter. Leave empty to use the linked event's type.",
    )
    date = models.DateField(default=timezone.localdate, help_text="Usually the event's date.")
    description = models.TextField(blank=True)
    cover = models.ForeignKey(
        'Photo', on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
        help_text='Leave empty to use the first photo.',
    )
    is_published = models.BooleanField(default=False, help_text='Unpublished albums are seen only by staff.')

    # Display settings (GA-6).
    layout = models.CharField(max_length=10, choices=LAYOUT_CHOICES, default=MASONRY)
    columns = models.PositiveSmallIntegerField(
        default=4, choices=[(n, f'{n} columns') for n in range(2, 7)],
        help_text='On a wide screen. Phones always show two.',
    )
    show_captions = models.BooleanField('Show captions under thumbnails', default=False,
                                        help_text='Captions always show in the full-screen viewer.')

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date', '-pk']      # say it again after counting photos: Django drops it from grouped queries

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:190] or 'album'
            slug, n = base, 1
            while Album.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                n += 1
                slug = f'{base}-{n}'
            self.slug = slug
        if self.event_id and not self.category_id:
            setup = getattr(self.event, 'setup', None)
            if setup is not None and setup.event_type_id:
                self.category_id = setup.event_type_id
        if self.conference_id and not self.category_id:
            self.category = EventType.objects.filter(slug='conference').first()
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('gallery:album', args=[self.slug])

    @property
    def cover_photo(self):
        if self.cover_id:
            return self.cover
        return self.photos.first()


def display_path(instance, filename):
    return f'gallery/{instance.album_id}/display/{filename}'


def thumbnail_path(instance, filename):
    return f'gallery/{instance.album_id}/thumbs/{filename}'


class Photo(models.Model):
    album = models.ForeignKey(Album, on_delete=models.CASCADE, related_name='photos')
    image = models.ImageField(upload_to=display_path, width_field='width', height_field='height')
    thumbnail = models.ImageField(upload_to=thumbnail_path,
                                  width_field='thumb_width', height_field='thumb_height')
    width = models.PositiveIntegerField(default=0)
    height = models.PositiveIntegerField(default=0)
    thumb_width = models.PositiveIntegerField(default=0)
    thumb_height = models.PositiveIntegerField(default=0)
    caption = models.CharField(max_length=300, blank=True,
                               help_text='Also read out by screen readers, so describe the photo.')
    order = models.PositiveIntegerField(default=0, db_index=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'pk']

    def __str__(self):
        return self.caption or f'Photo {self.pk}'

    @property
    def alt_text(self):
        return self.caption or f'Photo from {self.album.title}'

    def get_absolute_url(self):
        """A link that opens the album's viewer on this photo (GA-8)."""
        return f'{self.album.get_absolute_url()}#photo-{self.pk}'


@receiver(post_delete, sender=Photo)
def _delete_files(sender, instance, **kwargs):
    """Remove the files with the row — also when a whole album is deleted."""
    for field in (instance.image, instance.thumbnail):
        if field:
            field.storage.delete(field.name)
