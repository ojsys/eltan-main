from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.db import connection
from django.http import HttpResponse


def health(request):
    """For an uptime monitor: 200 when the app and its database answer."""
    with connection.cursor() as cursor:
        cursor.execute('SELECT 1')
    return HttpResponse('ok', content_type='text/plain')

urlpatterns = [
    path('healthz/', health, name='health'),
    path('admin/', admin.site.urls),
    path('accounts/', include('account.urls')),
    path('jeltan/', include('journal.urls')),
    path('events/', include('events.urls')),
    path('portfolio/', include('portfolio.urls')),
    path('members/', include('profiles.urls')),
    path('gallery/', include('gallery.urls')),
    path('staff/', include('staff.urls')),
    path('', include('membership.urls')),
    path('ckeditor/', include('ckeditor_uploader.urls')),
    #path('summernote/', include('django_summernote.urls')),

]

urlpatterns += static(settings.STATIC_URL, document_root=settings.STATICFILES_DIRS[0])
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATICFILES_DIRS[0])