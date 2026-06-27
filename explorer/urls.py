from django.urls import path
from . import views

urlpatterns = [
    path('', views.connect_view, name='connect'),
    path('explorer/', views.explorer_view, name='explorer'),
    path('disconnect/', views.disconnect_view, name='disconnect'),
    path('edit/', views.edit_view, name='edit'),
    path('create/', views.create_view, name='create'),
    path('delete/', views.delete_view, name='delete'),
    path('rename/', views.rename_view, name='rename'),
    path('upload/', views.upload_view, name='upload'),
    path('download/', views.download_view, name='download'),
    path('terminal/', views.terminal_view, name='terminal'),

]