from rest_framework import serializers

from accounts.serializers import PublicUserSerializer
from catalog.models import Book
from catalog.serializers import BookSerializer

from .models import Listing, Reservation, WantedBook
from .photos import PhotoField


class DescriptionField(serializers.CharField):
    """Browsers send line breaks as two characters in a form with a file, but as one in JSON."""

    def __init__(self, **kwargs):
        super().__init__(max_length=1000, required=False, allow_blank=True, **kwargs)

    def to_internal_value(self, data):
        return super().to_internal_value(data).replace("\r\n", "\n")


class ListingSerializer(serializers.ModelSerializer):
    seller = PublicUserSerializer(read_only=True)
    book = BookSerializer(read_only=True)
    book_id = serializers.PrimaryKeyRelatedField(
        queryset=Book.objects.all(), source="book", write_only=True
    )
    description = DescriptionField()
    photo = PhotoField(required=False, allow_null=True)

    class Meta:
        model = Listing
        fields = [
            "id",
            "seller",
            "book",
            "book_id",
            "condition",
            "price_npr",
            "description",
            "photo",
            "status",
            "created_at",
        ]
        read_only_fields = ["status"]


class ListingUpdateSerializer(serializers.ModelSerializer):
    description = DescriptionField()
    photo = PhotoField(required=False, allow_null=True)

    class Meta:
        model = Listing
        fields = ["condition", "price_npr", "description", "photo"]


class ReservationSerializer(serializers.ModelSerializer):
    listing = ListingSerializer(read_only=True)
    buyer = PublicUserSerializer(read_only=True)

    class Meta:
        model = Reservation
        fields = ["id", "listing", "buyer", "status", "expires_at", "created_at"]


class WantedSerializer(serializers.ModelSerializer):
    book = BookSerializer(read_only=True)
    book_id = serializers.PrimaryKeyRelatedField(
        queryset=Book.objects.all(), source="book", write_only=True
    )

    class Meta:
        model = WantedBook
        fields = ["id", "book", "book_id", "max_price_npr", "created_at"]
