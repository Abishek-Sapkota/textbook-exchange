import json
from importlib import import_module

from channels.auth import get_user
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.conf import settings
from django.core.cache import cache
from rest_framework.renderers import JSONRenderer

from .models import Message
from .serializers import MessageSerializer, NewMessageSerializer
from .services import conversations_for

RATE_LIMIT = 10
RATE_WINDOW_SECONDS = 10


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.conversation_id = self.scope["url_route"]["kwargs"]["pk"]
        self.group = f"chat.{self.conversation_id}"
        if not await self.may_participate():
            await self.close()
            return
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        if await self.too_fast():
            await self.send_json({"error": "You are sending messages too fast."})
            return
        user = await self.may_participate()
        if not user:
            await self.close()
            return
        body = parse_body(text_data)
        if body is None:
            await self.send_json({"error": 'Send {"body": "..."} with 1 to 2000 characters.'})
            return
        message = await self.save_message(user, body)
        await self.channel_layer.group_send(
            self.group, {"type": "chat.message", "message": message}
        )

    async def chat_message(self, event):
        # A socket can outlive its session, so check before delivering too.
        if await self.may_participate():
            await self.send_json(event["message"])
        else:
            await self.close()

    async def send_json(self, data):
        await self.send(text_data=json.dumps(data))

    async def too_fast(self):
        # Counted per user in the shared cache, so opening more sockets does not help.
        key = f"chat-rate:{self.scope['user'].pk}"
        await cache.aadd(key, 0, timeout=RATE_WINDOW_SECONDS)
        try:
            return await cache.aincr(key) > RATE_LIMIT
        except ValueError:  # the window ended between the two calls
            return False

    async def may_participate(self):
        """Return the user if their session is still valid and the conversation is theirs."""
        # scope["session"] is cached from the handshake, so load it again from the store.
        store = import_module(settings.SESSION_ENGINE).SessionStore
        user = await get_user({"session": store(self.scope["session"].session_key)})
        if not user.is_authenticated or not user.is_active:
            return None
        conversation = conversations_for(user).filter(pk=self.conversation_id)
        return user if await conversation.aexists() else None

    @database_sync_to_async
    def save_message(self, user, body):
        message = Message.objects.create(
            conversation_id=self.conversation_id, sender=user, body=body
        )
        # Round-trip through JSON: the channel layer only carries plain types.
        return json.loads(JSONRenderer().render(MessageSerializer(message).data))


def parse_body(text_data):
    """Return the cleaned message body, or None if the frame is not acceptable."""
    if text_data is None:
        return None
    try:
        data = json.loads(text_data)
    except (ValueError, RecursionError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("body"), str):
        return None
    message = NewMessageSerializer(data=data)
    return message.validated_data["body"] if message.is_valid() else None
