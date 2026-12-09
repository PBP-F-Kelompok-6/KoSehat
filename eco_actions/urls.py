from django.urls import path
from . import views

app_name = "eco_actions"
urlpatterns = [
    path("api/check-ins/", views.CheckInListCreateView.as_view(), name="checkins"),
    path("api/check-ins/<int:pk>/", views.CheckInDetailView.as_view(), name="checkin_detail"),
    path("api/weekly-summary/", views.WeeklySummaryView.as_view(), name="weekly_summary"),
]
