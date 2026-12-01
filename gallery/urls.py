from django.urls import path

from . import views

app_name = 'gallery'

urlpatterns = [
    path('', views.index, name='index'),
    path('<slug:slug>/', views.album, name='album'),
    path('<slug:slug>/manage/', views.manage, name='manage'),
    path('<slug:slug>/upload/', views.upload, name='upload'),
]
