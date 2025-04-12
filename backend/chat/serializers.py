from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from accounts.serializers import PublicUserSerializer
from listings.serializers import ListingSerializer

from .models import Conversation, Message


class MessageSerializer(serializers.ModelSerializer):
    sender = PublicUserSerializer(read_only=True)

    class Meta:
        model = Message
        fields = ["id", "sender", "body", "created_at"]


class NewMessageSerializer(serializers.Serializer):
    # CharField trims whitespace and rejects null and surrogate characters.
    body = serializers.CharField(max_length=2000)


class ConversationSerializer(serializers.ModelSerializer):
    listing = ListingSerializer(read_only=True)
    buyer = PublicUserSerializer(read_only=True)
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = ["id", "listing", "buyer", "last_message"]

    @extend_schema_field(MessageSerializer(allow_null=True))
    def get_last_message(self, conversation):
        # latest_messages is prefetched by the view and holds at most one message.
        for message in conversation.latest_messages:
            return MessageSerializer(message).data
        return None


class StartConversationSerializer(serializers.Serializer):
    listing_id = serializers.IntegerField()
