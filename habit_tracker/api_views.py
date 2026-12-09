from datetime import timedelta

from django.middleware.csrf import get_token
from django.http import JsonResponse
from django.utils import timezone
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.views.decorators.http import require_GET

from .api_serializers import (
    FocusSerializer,
    HabitLogSerializer,
    HabitSerializer,
    HabitSummarySerializer,
    HydrationSerializer,
    SleepSerializer,
)
from .forms import AddFocusTimeForm, AddHabitProgressForm
from .models import EnergyLog, Habit, HabitLog, HydrationLog, SleepLog
from .views import DAY_INITIALS, format_minutes, get_or_update_user_streak


class HabitMobileSessionAuthentication(SessionAuthentication):
    def enforce_csrf(self, request):
        return


class HabitAPIView(APIView):
    authentication_classes = (HabitMobileSessionAuthentication,)
    permission_classes = (IsAuthenticated,)


def selected_date(request):
    raw_date = request.query_params.get("date", "")
    if not raw_date:
        return timezone.localdate()
    try:
        return timezone.datetime.strptime(raw_date, "%Y-%m-%d").date()
    except ValueError:
        from rest_framework.exceptions import ValidationError

        raise ValidationError({"date": "Gunakan format YYYY-MM-DD."})


@require_GET
def csrf_token(request):
    return JsonResponse({"csrf_token": get_token(request)})


class HabitListCreateAPIView(HabitAPIView):
    def get(self, request):
        date = selected_date(request)
        habits = Habit.objects.filter(user=request.user, is_active=True).order_by("created_at")
        payload = []
        for habit in habits:
            log, _ = HabitLog.objects.get_or_create(habit=habit, date=date)
            item = HabitSerializer(habit).data
            item["log"] = HabitLogSerializer(log).data
            payload.append(item)
        return Response({"date": date.isoformat(), "habits": payload})

    def post(self, request):
        serializer = HabitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        habit = serializer.save(user=request.user)
        return Response(HabitSerializer(habit).data, status=status.HTTP_201_CREATED)


class HabitSummaryAPIView(HabitAPIView):
    def get(self, request):
        date = selected_date(request)
        habits = Habit.objects.filter(
            user=request.user,
            is_active=True,
            created_at__date__lte=date,
        ).order_by("created_at")
        logs = HabitLog.objects.filter(habit__in=habits, date=date).select_related("habit")
        logs_by_habit = {log.habit_id: log for log in logs}
        completed = sum(log.is_completed for log in logs)
        total = habits.count()

        hydration, _ = HydrationLog.objects.get_or_create(user=request.user, date=date)
        sleep, _ = SleepLog.objects.get_or_create(user=request.user, date=date)
        focus, _ = EnergyLog.objects.get_or_create(user=request.user, date=date)
        streak = get_or_update_user_streak(request.user, timezone.localdate())

        monday = date - timedelta(days=date.weekday())
        consistency = []
        for offset in range(7):
            day = monday + timedelta(days=offset)
            day_habits = habits.filter(created_at__date__lte=day)
            day_total = day_habits.count()
            day_completed = HabitLog.objects.filter(
                habit__in=day_habits,
                date=day,
                is_completed=True,
            ).count()
            consistency.append({
                "date": day.isoformat(),
                "day_name": DAY_INITIALS[day.weekday()],
                "percent": round(day_completed / day_total * 100) if day_total else 0,
                "is_current": day == timezone.localdate(),
                "is_future": day > timezone.localdate(),
            })

        habit_items = []
        for habit in habits:
            log = logs_by_habit.get(habit.id)
            if log is None:
                log = HabitLog(habit=habit, date=date)
            item = HabitSerializer(habit).data
            item["log"] = HabitLogSerializer(log).data
            habit_items.append(item)

        sleep_bars = []
        target_sleep_hours = sleep.target_hours
        for index in range(6, -1, -1):
            day_date = date - timedelta(days=index)
            day_sleep = SleepLog.objects.filter(
                user=request.user,
                date=day_date,
            ).first()
            if day_sleep is None:
                duration_minutes = 0
                day_target_sleep_hours = target_sleep_hours
            else:
                duration_minutes = day_sleep.duration_minutes
                day_target_sleep_hours = day_sleep.target_hours

            max_scale_minutes = max(day_target_sleep_hours * 60 * 1.25, 600)
            height_percent = max(
                0,
                min(100, int(duration_minutes / max_scale_minutes * 100)),
            )
            sleep_bars.append({
                "date": day_date.isoformat(),
                "day_initial": DAY_INITIALS[day_date.weekday()],
                "duration_minutes": duration_minutes,
                "duration_str": format_minutes(duration_minutes),
                "height_percent": height_percent,
                "is_latest": index == 0,
            })

        sleep_data = SleepSerializer(sleep).data
        sleep_data["bars"] = sleep_bars

        summary = {
            "total": total,
            "completed": completed,
            "progress_percent": int(completed / total * 100) if total else 0,
            "streak": streak.current_streak,
            "best_streak": streak.best_streak,
            "focus": FocusSerializer(focus).data,
            "hydration": HydrationSerializer(hydration).data,
            "sleep": sleep_data,
            "weekly_consistency": consistency,
        }
        return Response({
            "date": date.isoformat(),
            "habits": habit_items,
            "summary": HabitSummarySerializer(summary).data,
        })


class HabitToggleAPIView(HabitAPIView):
    def post(self, request, habit_id):
        habit = self._habit(request, habit_id)
        date = selected_date(request)
        log, _ = HabitLog.objects.get_or_create(habit=habit, date=date)
        log.current_value = 0 if log.is_completed else habit.target_value
        log.save()
        return Response(HabitLogSerializer(log).data)

    @staticmethod
    def _habit(request, habit_id):
        return get_object_or_404(
            Habit,
            id=habit_id,
            user=request.user,
            is_active=True,
        )


class HabitProgressAPIView(HabitAPIView):
    def post(self, request, habit_id):
        habit = HabitToggleAPIView._habit(request, habit_id)
        form = AddHabitProgressForm(request.data)
        if not form.is_valid():
            return Response({"errors": form.errors}, status=status.HTTP_400_BAD_REQUEST)
        date = selected_date(request)
        log, _ = HabitLog.objects.get_or_create(habit=habit, date=date)
        log.current_value += form.cleaned_data["additional_value"]
        log.save()
        return Response(HabitLogSerializer(log).data)


class HabitArchiveAPIView(HabitAPIView):
    def post(self, request, habit_id):
        habit = HabitToggleAPIView._habit(request, habit_id)
        habit.archive()
        return Response({"status": True, "message": "Kebiasaan berhasil diarsipkan."})


class HydrationAPIView(HabitAPIView):
    def post(self, request):
        date = selected_date(request)
        serializer = HydrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        amount = serializer.validated_data["amount_ml"]
        hydration, _ = HydrationLog.objects.get_or_create(user=request.user, date=date)
        hydration.amount_ml += amount
        hydration.save()
        return Response(HydrationSerializer(hydration).data)


class SleepAPIView(HabitAPIView):
    def post(self, request):
        date = selected_date(request)
        serializer = SleepSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sleep, _ = SleepLog.objects.get_or_create(user=request.user, date=date)
        for field, value in serializer.validated_data.items():
            setattr(sleep, field, value)
        sleep.save()
        return Response(SleepSerializer(sleep).data)


class FocusAPIView(HabitAPIView):
    def post(self, request):
        date = selected_date(request)
        focus, _ = EnergyLog.objects.get_or_create(user=request.user, date=date)
        if "additional_minutes" in request.data:
            form = AddFocusTimeForm(request.data)
            if not form.is_valid():
                return Response({"errors": form.errors}, status=status.HTTP_400_BAD_REQUEST)
            focus.logged_focus_minutes += form.cleaned_data["additional_minutes"]
            focus.save()
            return Response(FocusSerializer(focus).data)

        serializer = FocusSerializer(focus, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(FocusSerializer(focus).data)
