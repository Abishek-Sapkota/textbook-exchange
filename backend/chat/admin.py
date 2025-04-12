from django.contrib import admin

from .models import Conversation, Message


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ["id", "listing", "buyer", "created_at"]
    list_select_related = ["listing__book", "buyer"]
    raw_id_fields = ["listing", "buyer"]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ["id", "conversation", "sender", "created_at"]
    list_select_related = ["conversation", "sender"]
    raw_id_fields = ["conversation", "sender"]
