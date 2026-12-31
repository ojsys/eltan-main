from django.urls import path

from . import message_views, views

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
    path('posts/<int:pk>/thread/', views.thread, name='thread'),
    path('posts/<int:pk>/reactions/', views.reactions, name='reactions'),
    path('posts/<int:pk>/react/', views.react, name='react'),
    path('posts/<int:pk>/comment/', views.comment, name='comment'),
    path('comments/<int:pk>/react/', views.react_comment, name='react_comment'),
    path('comments/<int:pk>/reactions/', views.comment_reactions, name='comment_reactions'),
    path('comments/<int:pk>/delete/', views.delete_comment, name='delete_comment'),
    path('connections/', views.connections, name='connections'),
    path('connections/<int:pk>/respond/', views.respond, name='respond'),
    path('notifications/', views.notifications, name='notifications'),
    path('messages/', message_views.inbox, name='messages'),
    path('messages/updates/', message_views.updates, name='message_updates'),
    path('messages/people/', message_views.people, name='message_people'),
    path('messages/new-group/', message_views.new_group, name='new_group'),
    path('messages/<int:pk>/typing/', message_views.typing, name='typing'),
    path('messages/<int:pk>/add/', message_views.group_add, name='group_add'),
    path('messages/<int:pk>/rename/', message_views.group_rename, name='group_rename'),
    path('messages/<int:pk>/leave/', message_views.group_leave, name='group_leave'),
    path('messages/<int:pk>/remove/<int:user_id>/', message_views.group_remove, name='group_remove'),
    path('messages/<int:pk>/', message_views.conversation, name='conversation'),
    path('messages/<int:pk>/archive/', message_views.archive, name='archive_conversation'),
    path('messages/<int:pk>/delete/', message_views.clear, name='clear_conversation'),
    path('messages/to/<slug:username>/', message_views.compose, name='compose'),
    path('messages/m/<int:pk>/unsend/', message_views.unsend, name='unsend_message'),
    path('messages/m/<int:pk>/report/', message_views.report_message, name='report_message'),
    path('messages/m/<int:pk>/file/', message_views.message_file, name='message_file'),
    path('report/<str:kind>/<int:pk>/', views.report, name='report'),
    path('<slug:username>/', views.detail, name='detail'),
    path('<slug:username>/connect/', views.connect, name='connect'),
    path('<slug:username>/disconnect/', views.disconnect, name='disconnect'),
    path('<slug:username>/block/', message_views.block, name='block'),
]
