from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Kind(models.TextChoices):
        WANTED_MATCH = "wanted_match"
        RESERVED = "reserved"
        CANCELLED = "cancelled"
        EXPIRED = "expired"
        COMPLETED = "completed"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    kind = models.CharField(max_length=20, choices=Kind)
    listing = models.ForeignKey("listings.Listing", on_delete=models.CASCADE, related_name="+")
    dedupe_key = models.CharField(max_length=100)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        constraints = [models.UniqueConstraint(fields=["user", "dedupe_key"], name="notify_once")]

    def __str__(self):
        return f"{self.kind} for {self.user_id}"
