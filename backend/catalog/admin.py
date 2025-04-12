from django import forms
from django.contrib import admin

from .isbn import is_isbn13, normalise_isbn
from .models import Book, College, Course


class BookForm(forms.ModelForm):
    isbn13 = forms.CharField(required=False, max_length=32, label="ISBN-13")

    class Meta:
        model = Book
        fields = ["title", "authors", "edition", "isbn13", "courses"]

    def clean_isbn13(self):
        isbn = normalise_isbn(self.cleaned_data["isbn13"])
        if not isbn:
            return None
        if not is_isbn13(isbn):
            raise forms.ValidationError("Enter a valid ISBN-13.")
        return isbn


@admin.register(College)
class CollegeAdmin(admin.ModelAdmin):
    list_display = ["name", "city"]
    search_fields = ["name", "city"]


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ["name", "program", "semester"]
    list_filter = ["program", "semester"]
    search_fields = ["name"]


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    form = BookForm
    list_display = ["title", "authors", "edition", "isbn13"]
    search_fields = ["title", "authors", "isbn13"]
    filter_horizontal = ["courses"]
