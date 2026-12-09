from django.conf import settings
from django.db import models


class EcoActionCheckIn(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="eco_action_checkins")
    date = models.DateField()
    reusable_bottle = models.BooleanField()
    save_electricity = models.BooleanField()
    went_shopping = models.BooleanField()
    reusable_bag = models.BooleanField(null=True, blank=True)
    waste_categories = models.JSONField(blank=True)
    total_points = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date"]
        constraints = [models.UniqueConstraint(fields=["user", "date"], name="unique_eco_checkin_user_date")]
