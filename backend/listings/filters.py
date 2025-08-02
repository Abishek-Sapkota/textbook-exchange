from django_filters import rest_framework as filters

from catalog.models import Book
from catalog.search import search_books

from .models import Listing


class ListingFilter(filters.FilterSet):
    search = filters.CharFilter(method="filter_search", max_length=200)
    book = filters.NumberFilter(field_name="book_id")
    # Applied together in filter_queryset, not one at a time.
    course = filters.NumberFilter(method="skip")
    semester = filters.NumberFilter(method="skip")
    program = filters.CharFilter(method="skip", max_length=80)
    college = filters.NumberFilter(field_name="seller__college_id")
    min_price = filters.NumberFilter(field_name="price_npr", lookup_expr="gte")
    max_price = filters.NumberFilter(field_name="price_npr", lookup_expr="lte")
    condition = filters.ChoiceFilter(choices=Listing.Condition.choices)
    # After search, whose best-match order it replaces.
    sort = filters.ChoiceFilter(choices=[("price", "Cheapest first")], method="filter_sort")

    def filter_search(self, queryset, name, value):
        return search_books(queryset, value, prefix="book__")

    def filter_sort(self, queryset, name, value):
        # The model's order breaks ties, so pages never repeat or miss a listing.
        return queryset.order_by("price_npr", *Listing._meta.ordering)

    def skip(self, queryset, name, value):
        return queryset

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        conditions = {}
        if self.form.cleaned_data["course"] is not None:
            conditions["courses__id"] = self.form.cleaned_data["course"]
        if self.form.cleaned_data["semester"] is not None:
            conditions["courses__semester"] = self.form.cleaned_data["semester"]
        if self.form.cleaned_data["program"]:
            conditions["courses__program__iexact"] = self.form.cleaned_data["program"]
        if conditions:
            # One filter() call, so both must match the same course. The subquery
            # keeps a book with several matching courses from repeating a listing.
            queryset = queryset.filter(book__in=Book.objects.filter(**conditions))
        return queryset
