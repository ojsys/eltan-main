from django.urls import path

from . import views

app_name = 'staff'

urlpatterns = [
    path('', views.home, name='home'),
    path('events/', views.event_list, name='events'),
    path('events/new/', views.event_new, name='event_new'),
    path('events/<int:pk>/', views.event_edit, name='event_edit'),
    path('events/<int:pk>/unpublish/', views.event_unpublish, name='event_unpublish'),
    path('events/<int:pk>/delete/', views.event_delete, name='event_delete'),
    path('gallery/', views.album_list, name='albums'),
    path('gallery/new/', views.album_new, name='album_new'),
    path('gallery/<int:pk>/', views.album_edit, name='album_edit'),
    path('gallery/<int:pk>/show/', views.album_show, name='album_show'),
    path('gallery/<int:pk>/delete/', views.album_delete, name='album_delete'),
    path('content/<slug:slug>/', views.content_list, name='content'),
    path('content/<slug:slug>/new/', views.content_new, name='content_new'),
    path('content/<slug:slug>/<int:pk>/', views.content_edit, name='content_edit'),
    path('content/<slug:slug>/<int:pk>/delete/', views.content_delete, name='content_delete'),
    path('content/<slug:slug>/<int:pk>/move/', views.content_move, name='content_move'),
    path('content/<slug:slug>/<int:pk>/show/', views.content_show, name='content_show'),
    path('settings/<slug:slug>/', views.single_edit, name='single'),
]
