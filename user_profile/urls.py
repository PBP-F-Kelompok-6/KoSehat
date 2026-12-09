from django.urls import path
from . import api_views, views

app_name = 'user_profile'

urlpatterns = [
    path('api/login/', api_views.login_api, name='login_api'),
    path('api/logout/', api_views.logout_api, name='logout_api'),
    path('api/profile/', api_views.profile_api, name='profile_api'),
    path('api/csrf/', api_views.csrf_api, name='csrf_api'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
]