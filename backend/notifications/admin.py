from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "kind", "listing", "read_at", "created_at"]
    list_filter = ["kind"]
    list_select_related = ["user", "listing__book"]
    raw_id_fields = ["user", "listing"]
