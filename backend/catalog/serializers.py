from rest_framework import serializers

from .models import Book, College, Course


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

    class Meta:
        model = Book
        fields = ["id", "title", "authors", "edition", "isbn13", "courses"]
