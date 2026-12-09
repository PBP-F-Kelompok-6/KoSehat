from datetime import date, timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import EcoActionCheckIn
from .serializers import EcoActionCheckInSerializer

WEEKLY_TARGET = 180
DUPLICATE_MESSAGE = "Check-in pada tanggal ini sudah ada."


def duplicate_response(existing_id):
    return Response({"ok": False, "code": "duplicate_check_in", "message": DUPLICATE_MESSAGE, "existing_check_in_id": existing_id, "errors": {"date": DUPLICATE_MESSAGE}}, status=status.HTTP_400_BAD_REQUEST)


def parse_date(value):
    if not isinstance(value, str) or len(value) != 10:
        raise ValueError
    result = date.fromisoformat(value)
    if result.isoformat() != value:
        raise ValueError
    return result


def validation_errors(errors):
    # Preserve the existing {ok, errors} envelope and one message per field.
    return {key: str(value[0]) if isinstance(value, list) and value else value for key, value in errors.items()}


class EcoMobileSessionAuthentication(SessionAuthentication):
    """Match the group's mobile API session policy for Eco Actions only.

    This deliberately removes CSRF protection from these authenticated views.
    See the API README for the resulting risk and deployment considerations.
    """

    def enforce_csrf(self, request):
        return


class EcoAPIView(APIView):
    authentication_classes = [EcoMobileSessionAuthentication]
    permission_classes = [IsAuthenticated]

    def handle_exception(self, exc):
        response = super().handle_exception(exc)
        if response.status_code in (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN):
            response.data = {"ok": False, "message": str(response.data.get("detail", "Akses ditolak."))}
        elif response.status_code == status.HTTP_400_BAD_REQUEST:
            response.data = {"ok": False, "message": str(response.data.get("detail", "Data tidak valid."))}
        return response

    def persist(self, request, instance=None):
        serializer = EcoActionCheckInSerializer(instance, data=request.data, partial=request.method == "PATCH", context={"request": request})
        if not serializer.is_valid():
            existing_id = getattr(serializer, "duplicate_check_in_id", None)
            if existing_id is not None:
                return duplicate_response(existing_id)
            return Response({"ok": False, "errors": validation_errors(serializer.errors)}, status=status.HTTP_400_BAD_REQUEST)
        try:
            with transaction.atomic():
                if instance is None:
                    obj = serializer.save(user=request.user)
                else:
                    obj = serializer.save()
        except IntegrityError:
            check_date = serializer.validated_data.get("date", getattr(instance, "date", None))
            existing_id = EcoActionCheckIn.objects.filter(user=request.user, date=check_date).exclude(pk=getattr(instance, "pk", None)).values_list("pk", flat=True).first()
            if existing_id is not None:
                return duplicate_response(existing_id)
            raise
        return Response({"ok": True, "check_in": EcoActionCheckInSerializer(obj).data}, status=status.HTTP_201_CREATED if instance is None else status.HTTP_200_OK)


class CheckInListCreateView(EcoAPIView):
    def get(self, request):
        params = request.query_params
        if "week" in params and ("start_date" in params or "end_date" in params):
            return Response({"ok": False, "message": "Gunakan week atau rentang tanggal, bukan keduanya."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            query = EcoActionCheckIn.objects.filter(user=request.user)
            if "week" in params:
                selected = parse_date(params["week"])
                start = selected - timedelta(days=selected.weekday())
                end = start + timedelta(days=6)
                query = query.filter(date__range=(start, end))
            else:
                start = parse_date(params["start_date"]) if "start_date" in params else None
                end = parse_date(params["end_date"]) if "end_date" in params else None
                if start and end and start > end:
                    raise ValueError
                if start:
                    query = query.filter(date__gte=start)
                if end:
                    query = query.filter(date__lte=end)
        except (ValueError, OverflowError):
            return Response({"ok": False, "message": "Tanggal atau rentang tanggal tidak valid; gunakan YYYY-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"ok": True, "check_ins": EcoActionCheckInSerializer(query, many=True).data})

    def post(self, request):
        return self.persist(request)


class CheckInDetailView(EcoAPIView):
    def get_checkin(self, request, pk):
        return EcoActionCheckIn.objects.filter(pk=pk, user=request.user).first()

    def get(self, request, pk):
        obj = self.get_checkin(request, pk)
        if obj is None:
            return Response({"ok": False, "message": "Check-in tidak ditemukan."}, status=status.HTTP_404_NOT_FOUND)
        return Response({"ok": True, "check_in": EcoActionCheckInSerializer(obj).data})

    def update(self, request, pk):
        obj = self.get_checkin(request, pk)
        if obj is None:
            return Response({"ok": False, "message": "Check-in tidak ditemukan."}, status=status.HTTP_404_NOT_FOUND)
        return self.persist(request, obj)

    put = update
    patch = update

    def delete(self, request, pk):
        obj = self.get_checkin(request, pk)
        if obj is None:
            return Response({"ok": False, "message": "Check-in tidak ditemukan."}, status=status.HTTP_404_NOT_FOUND)
        obj.delete()
        return Response({"ok": True, "message": "Check-in dihapus."})


class WeeklySummaryView(EcoAPIView):
    def get(self, request):
        try:
            selected = parse_date(request.query_params["week"]) if "week" in request.query_params else timezone.localdate()
            start = selected - timedelta(days=selected.weekday())
            end = start + timedelta(days=6)
        except (ValueError, OverflowError):
            return Response({"ok": False, "message": "Tanggal minggu tidak valid; gunakan YYYY-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)
        entries = {obj.date: obj.total_points for obj in EcoActionCheckIn.objects.filter(user=request.user, date__range=(start, end))}
        daily = [{"date": (start + timedelta(days=i)).isoformat(), "points": entries.get(start + timedelta(days=i), 0)} for i in range(7)]
        total = sum(entries.values())
        return Response({"ok": True, "week_start": start.isoformat(), "week_end": end.isoformat(), "total_points": total, "weekly_target": WEEKLY_TARGET, "target_reached": total >= WEEKLY_TARGET, "check_in_count": len(entries), "daily_points": daily})
