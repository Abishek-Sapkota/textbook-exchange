from rest_framework import generics
from rest_framework.permissions import AllowAny

from .models import Book, College, Course
from .search import search_books
from .serializers import (
    BookQuerySerializer,
    BookSerializer,
    CollegeSerializer,
    CourseSerializer,
)


class CollegeList(generics.ListAPIView):
    queryset = College.objects.all()
    serializer_class = CollegeSerializer
    permission_classes = [AllowAny]
    pagination_class = None


class CourseList(generics.ListAPIView):
    queryset = Course.objects.all()
    serializer_class = CourseSerializer
    permission_classes = [AllowAny]
    pagination_class = None


class BookListCreate(generics.ListCreateAPIView):
    serializer_class = BookSerializer

    def get_queryset(self):
        query = BookQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data
        books = Book.objects.prefetch_related("courses")

        lookups = {"course": "pk", "semester": "semester", "program": "program__iexact"}
        course_filter = {lookups[name]: params[name] for name in lookups if name in params}
        if course_filter:
            # One subquery: a single course must match everything, and no book repeats.
            courses = Course.objects.filter(**course_filter)
            books = books.filter(pk__in=Book.objects.filter(courses__in=courses).values("pk"))

        search = params.get("search")
        return search_books(books, search) if search else books
