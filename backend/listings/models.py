from django.conf import settings
from django.db import models


class Listing(models.Model):
    class Condition(models.TextChoices):
        NEW = "new"
        GOOD = "good"
        FAIR = "fair"
        WORN = "worn"

    class Status(models.TextChoices):
        ACTIVE = "active"
        RESERVED = "reserved"
        SOLD = "sold"
        WITHDRAWN = "withdrawn"

    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="listings"
    )
    book = models.ForeignKey("catalog.Book", on_delete=models.PROTECT, related_name="listings")
    condition = models.CharField(max_length=10, choices=Condition)
    price_npr = models.PositiveIntegerField()
    description = models.TextField(max_length=1000, blank=True)
    # Only ever set through PhotoField, which cleans the file.
    photo = models.ImageField(upload_to="listings/", blank=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["status", "-created_at"], name="listing_status_created")]

    def __str__(self):
        return f"{self.book} (Rs. {self.price_npr})"


class Reservation(models.Model):
    class Status(models.TextChoices):
        HELD = "held"
        COMPLETED = "completed"
        CANCELLED = "cancelled"
        EXPIRED = "expired"

    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="reservations")
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reservations"
    )
    status = models.CharField(max_length=10, choices=Status, default=Status.HELD)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["listing"],
                condition=models.Q(status="held"),
                name="one_held_reservation_per_listing",
            )
        ]
        indexes = [
            models.Index(
                fields=["expires_at"], condition=models.Q(status="held"), name="held_by_expiry"
            )
        ]

    def __str__(self):
        return f"{self.listing_id} held by {self.buyer_id}: {self.status}"


class WantedBook(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wanted_books"
    )
    book = models.ForeignKey("catalog.Book", on_delete=models.CASCADE, related_name="wanted_by")
    max_price_npr = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["user", "book"], name="wanted_once")]

    def __str__(self):
        return f"{self.user_id} wants {self.book_id}"
