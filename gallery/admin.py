from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from .models import Album, Photo


class PhotoInline(admin.TabularInline):
    model = Photo
    extra = 0
    fields = ('preview', 'caption', 'order')
    readonly_fields = ('preview',)
    max_num = 0          # photos are added on the album's manage page, where uploads are resized
    can_delete = True

    @admin.display(description='Photo')
    def preview(self, obj):
        return format_html('<img src="{}" alt="" style="height:60px; border-radius:4px;">', obj.thumbnail.url) \
            if obj.thumbnail else '—'


@admin.register(Album)
class AlbumAdmin(admin.ModelAdmin):
    list_display = ('title', 'date', 'event', 'category', 'photo_count', 'is_published', 'manage_link')
    list_filter = ('is_published', 'category', 'date')
    search_fields = ('title', 'event__event_title')
    prepopulated_fields = {'slug': ('title',)}
    autocomplete_fields = ()
    raw_id_fields = ('event', 'conference', 'cover')
    readonly_fields = ('manage_link',)
    fieldsets = (
        (None, {'fields': ('title', 'slug', 'event', 'conference', 'category', 'date', 'description', 'is_published',
                           'manage_link')}),
        ('Display', {'fields': ('layout', 'columns', 'show_captions', 'cover')}),
    )
    inlines = [PhotoInline]

    @admin.display(description='Photos')
    def photo_count(self, obj):
        return obj.photos.count()

    @admin.display(description='Photos')
    def manage_link(self, obj):
        if not obj.pk:
            return 'Save the album, then upload photos.'
        return format_html('<a href="{}" target="_blank">Upload and arrange photos</a>',
                           reverse('staff:album_edit', args=[obj.pk]))

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
