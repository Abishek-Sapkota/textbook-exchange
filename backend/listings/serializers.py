from rest_framework import serializers

from accounts.serializers import PublicUserSerializer
from catalog.models import Book
from catalog.serializers import BookSerializer

from .models import Listing, Reservation, WantedBook


class ListingSerializer(serializers.ModelSerializer):
    seller = PublicUserSerializer(read_only=True)
    book = BookSerializer(read_only=True)
    book_id = serializers.PrimaryKeyRelatedField(
        queryset=Book.objects.all(), source="book", write_only=True
    )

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
            "status",
            "created_at",
        ]
        read_only_fields = ["status"]


class ListingUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Listing
        fields = ["condition", "price_npr", "description"]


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
