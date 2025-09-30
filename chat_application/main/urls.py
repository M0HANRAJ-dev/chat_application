from django.urls import path
from . import views

urlpatterns = [
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('', views.user_list_view, name='user_list'),
    path('chat/<str:username>/', views.chat_view, name='chat'),
    path("chat/<str:username>/mark_read/", views.mark_read, name="mark_read"),

]
