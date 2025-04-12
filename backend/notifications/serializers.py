from rest_framework import serializers

from listings.serializers import ListingSerializer

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    listing = ListingSerializer(read_only=True)

    class Meta:
        model = Notification
        fields = ["id", "kind", "listing", "read_at", "created_at"]
