from rest_framework import serializers

from accounts.serializers import PublicUserSerializer
from catalog.models import Book
from catalog.serializers import BookSerializer

from .models import Listing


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
