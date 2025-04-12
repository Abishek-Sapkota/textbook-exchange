from django.urls import path

from . import views

urlpatterns = [
    path("colleges/", views.CollegeList.as_view()),
    path("courses/", views.CourseList.as_view()),
    path("books/", views.BookListCreate.as_view()),
]
