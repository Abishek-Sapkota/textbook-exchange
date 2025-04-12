from django.db import IntegrityError, transaction
from rest_framework import serializers

from .isbn import is_isbn13, normalise_isbn
from .models import Book, College, Course

ISBN_TAKEN = "A book with this ISBN already exists."


class CollegeSerializer(serializers.ModelSerializer):
    class Meta:
        model = College
        fields = ["id", "name", "city"]


class CourseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Course
        fields = ["id", "program", "semester", "name"]


class BookSerializer(serializers.ModelSerializer):
    courses = CourseSerializer(many=True, read_only=True)
    course_ids = serializers.PrimaryKeyRelatedField(
        source="courses",
        queryset=Course.objects.all(),
        many=True,
        write_only=True,
        required=False,
    )
    # Longer than the column because input may contain hyphens and spaces.
    isbn13 = serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=32)

    class Meta:
        model = Book
        fields = ["id", "title", "authors", "edition", "isbn13", "courses", "course_ids"]

    def validate_isbn13(self, value):
        isbn = normalise_isbn(value or "")
        if not isbn:
            return None
        if not is_isbn13(isbn):
            raise serializers.ValidationError("Enter a valid ISBN-13.")
        if Book.objects.filter(isbn13=isbn).exists():
            raise serializers.ValidationError(ISBN_TAKEN)
        return isbn

    def create(self, validated_data):
        try:
            with transaction.atomic():
                return super().create(validated_data)
        except IntegrityError as error:
            # Another request saved the same ISBN after validate_isbn13 ran.
            raise serializers.ValidationError({"isbn13": [ISBN_TAKEN]}) from error


class BookQuerySerializer(serializers.Serializer):
    search = serializers.CharField(required=False, max_length=200)
    course = serializers.IntegerField(required=False, min_value=1, max_value=2**63 - 1)
    semester = serializers.IntegerField(required=False, min_value=1, max_value=10)
    program = serializers.CharField(required=False, max_length=80)
