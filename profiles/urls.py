from django.urls import path

from . import views

app_name = 'profiles'

# Fixed paths come before <username>; RESERVED_USERNAMES keeps members from taking them.
urlpatterns = [
    path('', views.home, name='home'),
    path('directory/', views.directory, name='directory'),
    path('me/', views.my_profile, name='me'),
    path('me/edit/', views.edit, name='edit'),
    path('me/publish/', views.set_published, name='set_published'),
    path('me/privacy/', views.privacy, name='privacy'),
    path('feed/', views.feed, name='feed'),
    path('updates/<int:pk>/delete/', views.delete_update, name='delete_update'),
    path('posts/<int:pk>/', views.post, name='post'),
    path('posts/<int:pk>/react/', views.react, name='react'),
    path('posts/<int:pk>/comment/', views.comment, name='comment'),
    path('comments/<int:pk>/delete/', views.delete_comment, name='delete_comment'),
    path('connections/', views.connections, name='connections'),
    path('connections/<int:pk>/respond/', views.respond, name='respond'),
    path('notifications/', views.notifications, name='notifications'),
    path('report/<str:kind>/<int:pk>/', views.report, name='report'),
    path('<slug:username>/', views.detail, name='detail'),
    path('<slug:username>/connect/', views.connect, name='connect'),
    path('<slug:username>/disconnect/', views.disconnect, name='disconnect'),
]
