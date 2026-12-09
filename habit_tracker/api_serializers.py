from rest_framework import serializers

from .models import EnergyLog, Habit, HabitLog, HydrationLog, SleepLog


class HabitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Habit
        fields = (
            "id", "title", "category", "target_value", "unit",
            "is_active", "created_at", "archived_at",
        )
        read_only_fields = ("id", "is_active", "created_at", "archived_at")


class HabitLogSerializer(serializers.ModelSerializer):
    progress_percent = serializers.IntegerField(read_only=True)

    class Meta:
        model = HabitLog
        fields = (
            "id", "habit", "date", "current_value", "is_completed",
            "logged_time", "progress_percent",
        )
        read_only_fields = ("id", "is_completed", "logged_time", "progress_percent")


class HydrationSerializer(serializers.ModelSerializer):
    amount_ml = serializers.IntegerField(min_value=1)
    remaining_ml = serializers.IntegerField(read_only=True)
    progress_percent = serializers.IntegerField(read_only=True)
    target_reached = serializers.BooleanField(read_only=True)

    class Meta:
        model = HydrationLog
        fields = (
            "date", "amount_ml", "target_ml", "remaining_ml",
            "progress_percent", "target_reached",
        )
        read_only_fields = ("date", "target_ml", "remaining_ml", "progress_percent", "target_reached")


class SleepSerializer(serializers.ModelSerializer):
    target_minutes = serializers.IntegerField(read_only=True)
    sleep_status = serializers.CharField(read_only=True)

    class Meta:
        model = SleepLog
        fields = (
            "date", "duration_minutes", "target_hours", "target_minutes",
            "sleep_status",
        )
        read_only_fields = ("date", "target_minutes", "sleep_status")


class SleepSummarySerializer(SleepSerializer):
    bars = serializers.ListField(child=serializers.DictField(), required=False)

    class Meta(SleepSerializer.Meta):
        fields = SleepSerializer.Meta.fields + ("bars",)


class FocusSerializer(serializers.ModelSerializer):
    focus_target_reached = serializers.BooleanField(read_only=True)

    class Meta:
        model = EnergyLog
        fields = (
            "date", "focus_minutes", "logged_focus_minutes",
            "focus_target_reached",
        )
        read_only_fields = ("date", "focus_target_reached")


class HabitSummarySerializer(serializers.Serializer):
    total = serializers.IntegerField()
    completed = serializers.IntegerField()
    progress_percent = serializers.IntegerField()
    streak = serializers.IntegerField()
    best_streak = serializers.IntegerField()
    focus = FocusSerializer()
    hydration = HydrationSerializer()
    sleep = SleepSummarySerializer()
    weekly_consistency = serializers.ListField(child=serializers.DictField())
