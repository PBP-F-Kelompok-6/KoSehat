from django.utils import timezone
from rest_framework import serializers

from .models import EcoActionCheckIn


class StrictBooleanField(serializers.BooleanField):
    def to_internal_value(self, data):
        if type(data) is not bool:
            self.fail("invalid", input=data)
        return data


class EcoActionCheckInSerializer(serializers.ModelSerializer):
    reusable_bottle = StrictBooleanField()
    save_electricity = StrictBooleanField()
    went_shopping = StrictBooleanField()
    reusable_bag = StrictBooleanField(allow_null=True, required=False)
    waste_categories = serializers.ListField(child=serializers.CharField(), allow_empty=False)
    points_breakdown = serializers.SerializerMethodField()

    class Meta:
        model = EcoActionCheckIn
        fields = ("id", "date", "reusable_bottle", "save_electricity", "went_shopping", "reusable_bag", "waste_categories", "total_points", "points_breakdown", "created_at", "updated_at")
        read_only_fields = ("id", "total_points", "created_at", "updated_at")

    def validate_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("Tanggal mendatang tidak diperbolehkan.")
        return value

    def validate_waste_categories(self, value):
        if any(item not in {"organic", "recyclable", "residual"} for item in value):
            raise serializers.ValidationError("Kategori tidak valid.")
        if len(set(value)) != len(value):
            raise serializers.ValidationError("Kategori tidak boleh duplikat.")
        return value

    def validate(self, attrs):
        instance = self.instance
        shopping = attrs.get("went_shopping", getattr(instance, "went_shopping", None))
        if not self.partial and "reusable_bag" not in attrs:
            if shopping is False:
                attrs["reusable_bag"] = None
            elif shopping is True:
                raise serializers.ValidationError({"reusable_bag": "Wajib diisi jika berbelanja."})
        bag = attrs.get("reusable_bag", getattr(instance, "reusable_bag", None))
        if shopping is False and bag is not None:
            raise serializers.ValidationError({"reusable_bag": "Harus null jika tidak berbelanja."})
        if shopping is True and bag is None:
            raise serializers.ValidationError({"reusable_bag": "Wajib diisi jika berbelanja."})
        if instance is None and shopping is False and "reusable_bag" not in attrs:
            attrs["reusable_bag"] = None
        check_date = attrs.get("date", getattr(instance, "date", None))
        if check_date:
            existing = EcoActionCheckIn.objects.filter(user=self.context["request"].user, date=check_date).exclude(pk=getattr(instance, "pk", None)).values_list("pk", flat=True).first()
            if existing is not None:
                self.duplicate_check_in_id = existing
                raise serializers.ValidationError({"date": "Check-in pada tanggal ini sudah ada."})
        return attrs

    @staticmethod
    def calculate_points_breakdown(values):
        return {
            "reusable_bottle": 10 if values["reusable_bottle"] else 0,
            "save_electricity": 10 if values["save_electricity"] else 0,
            "reusable_bag": 10 if values["went_shopping"] and values["reusable_bag"] else 0,
            "waste_sorting": 10 if values["waste_categories"] else 0,
        }

    def get_points_breakdown(self, obj):
        values = {key: getattr(obj, key) for key in ("reusable_bottle", "save_electricity", "went_shopping", "reusable_bag", "waste_categories")}
        return self.calculate_points_breakdown(values)

    def create(self, validated_data):
        validated_data["total_points"] = sum(self.calculate_points_breakdown(validated_data).values())
        return super().create(validated_data)

    def update(self, instance, validated_data):
        values = {key: validated_data.get(key, getattr(instance, key)) for key in ("reusable_bottle", "save_electricity", "went_shopping", "reusable_bag", "waste_categories")}
        validated_data["total_points"] = sum(self.calculate_points_breakdown(values).values())
        return super().update(instance, validated_data)
