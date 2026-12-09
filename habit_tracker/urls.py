from django.urls import path
from . import api_views, views

app_name = "habit_tracker"

urlpatterns = [
    path("",views.habit_tracker_view,name="index",),
    path("api/habits/",views.get_habits_json,name="get_habits",),
    path("api/add/",views.add_habit_ajax,name="add_habit",),
    path("api/toggle/<int:habit_id>/",views.toggle_habit_ajax,name="toggle_habit",),
    path("api/progress/<int:habit_id>/",views.add_habit_progress_ajax,name="add_habit_progress",),
    path("api/delete/<int:habit_id>/",views.delete_habit_ajax,name="delete_habit",),
    path("api/energy/",views.log_energy_ajax,name="log_energy",),
    path("api/focus/add/",views.add_focus_time_ajax,name="add_focus_time",),
    path("api/sleep/settings/",views.log_sleep_settings_ajax,name="log_sleep_settings",),
    path("api/hydration/add/",views.add_hydration_ajax,name="add_hydration",),
    path("api/v1/csrf/", api_views.csrf_token, name="api_csrf_token"),
    path("api/v1/summary/", api_views.HabitSummaryAPIView.as_view(), name="api_summary"),
    path("api/v1/habits/", api_views.HabitListCreateAPIView.as_view(), name="api_habits"),
    path("api/v1/habits/<int:habit_id>/toggle/", api_views.HabitToggleAPIView.as_view(), name="api_habit_toggle"),
    path("api/v1/habits/<int:habit_id>/progress/", api_views.HabitProgressAPIView.as_view(), name="api_habit_progress"),
    path("api/v1/habits/<int:habit_id>/archive/", api_views.HabitArchiveAPIView.as_view(), name="api_habit_archive"),
    path("api/v1/hydration/", api_views.HydrationAPIView.as_view(), name="api_hydration"),
    path("api/v1/sleep/", api_views.SleepAPIView.as_view(), name="api_sleep"),
    path("api/v1/focus/", api_views.FocusAPIView.as_view(), name="api_focus"),
]
