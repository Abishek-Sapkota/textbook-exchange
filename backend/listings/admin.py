from django.contrib import admin

from . import services
from .models import Listing, Reservation, WantedBook


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    list_display = ["id", "book", "seller", "price_npr", "status", "created_at"]
    list_filter = ["status", "condition"]
    list_select_related = ["book", "seller"]
    search_fields = ["book__title", "book__isbn13", "seller__email"]
    raw_id_fields = ["seller", "book"]
    # Status changes must go through services, which keep reservations in step.
    # Photos are cleaned on upload through the API, so the admin can only remove them.
    readonly_fields = ["status", "photo"]
    actions = ["remove_photos"]

    @admin.action(description="Remove photos", permissions=["change"])
    def remove_photos(self, request, queryset):
        for listing in queryset.exclude(photo=""):
            services.remove_photo(listing.pk)

    def save_model(self, request, obj, form, change):
        if change:
            # Leave status alone: the book may have been reserved while the form was open.
            obj.save(update_fields=[*form.changed_data, "updated_at"])
        else:
            obj.save()


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    """View only, for the same reason."""

    list_display = ["id", "listing", "buyer", "status", "expires_at"]
    list_filter = ["status"]
    list_select_related = ["listing__book", "buyer"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(WantedBook)
class WantedBookAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "book", "max_price_npr"]
    list_select_related = ["user", "book"]
    raw_id_fields = ["user", "book"]
