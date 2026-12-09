from django.urls import path

from . import api_views

app_name = 'meal_api'

urlpatterns = [
    path('plans/', api_views.plan_list_api, name='plan_list'),
    path('create-flutter/', api_views.plan_create_api, name='plan_create'),
]
