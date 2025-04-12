import json

import msgpack
import pytest
from channels.auth import AuthMiddlewareStack
from channels.db import database_sync_to_async
from channels.layers import get_channel_layer
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.conf import settings
from django.test import Client

from accounts.models import User
from chat import consumers
from chat.models import Message
from chat.routing import websocket_urlpatterns

from .conftest import client_for

pytestmark = pytest.mark.django_db(transaction=True)

application = AuthMiddlewareStack(URLRouter(websocket_urlpatterns))


def login(user):
    client = Client()
    client.force_login(user)
    return client


def socket_for(conversation, client=None):
    headers = []
    if client:
        cookie = f"{settings.SESSION_COOKIE_NAME}={client.session.session_key}"
        headers = [(b"cookie", cookie.encode())]
    return WebsocketCommunicator(application, f"/ws/conversations/{conversation.id}/", headers)


async def connect(conversation, user):
    client = await database_sync_to_async(login)(user)
    socket = await database_sync_to_async(socket_for)(conversation, client)
    connected, _ = await socket.connect()
    assert connected
    return socket, client


async def assert_closed(socket):
    assert (await socket.receive_output())["type"] == "websocket.close"


async def test_message_reaches_both_sides_and_matches_rest(conversation, buyer, seller):
    buyer_socket, _ = await connect(conversation, buyer)
    seller_socket, _ = await connect(conversation, seller)

    await buyer_socket.send_json_to({"body": "  Is it available?  "})
    received = await buyer_socket.receive_json_from()
    assert await seller_socket.receive_json_from() == received
    assert received["body"] == "Is it available?"
    assert received["sender"]["id"] == buyer.id

    def from_rest():
        url = f"/api/conversations/{conversation.id}/messages/"
        return json.loads(client_for(seller).get(url).content)["results"][0]

    assert await database_sync_to_async(from_rest)() == received
    await buyer_socket.disconnect()
    await seller_socket.disconnect()


async def test_client_supplied_identity_is_ignored(conversation, buyer, seller):
    socket, _ = await connect(conversation, buyer)
    await socket.send_json_to(
        {"body": "hi", "sender": seller.id, "sender_id": seller.id, "username": "seller"}
    )
    assert (await socket.receive_json_from())["sender"]["id"] == buyer.id
    assert (await Message.objects.aget()).sender_id == buyer.id
    await socket.disconnect()


async def test_html_is_kept_as_plain_text(conversation, buyer):
    html = '<img src=x onerror="alert(1)"> & <b>bold</b>'
    socket, _ = await connect(conversation, buyer)
    await socket.send_json_to({"body": html})
    assert (await socket.receive_json_from())["body"] == html
    assert (await Message.objects.aget()).body == html
    await socket.disconnect()


async def test_anonymous_is_rejected(conversation):
    connected, _ = await socket_for(conversation).connect()
    assert not connected


async def test_outsider_is_rejected(conversation, outsider):
    client = await database_sync_to_async(login)(outsider)
    socket = await database_sync_to_async(socket_for)(conversation, client)
    connected, _ = await socket.connect()
    assert not connected


async def test_malformed_input_keeps_the_socket_open(conversation, buyer, monkeypatch):
    monkeypatch.setattr(consumers, "RATE_LIMIT", 100)
    socket, _ = await connect(conversation, buyer)
    frames = [
        "not json",
        "[1, 2]",
        '"text"',
        "null",
        "{}",
        '{"body": 5}',
        '{"body": null}',
        '{"body": ["a"]}',
        '{"body": "   "}',
        '{"body": "a\\u0000b"}',
        '{"body": "\\ud800"}',
        "[" * 100_000,
        json.dumps({"body": "x" * 2001}),
    ]
    for frame in frames:
        await socket.send_to(text_data=frame)
        assert set(await socket.receive_json_from()) == {"error"}, frame[:40]
    await socket.send_to(bytes_data=b'{"body": "hi"}')
    assert set(await socket.receive_json_from()) == {"error"}
    assert not await Message.objects.aexists()

    await socket.send_json_to({"body": "x" * 2000})
    assert len((await socket.receive_json_from())["body"]) == 2000
    await socket.disconnect()


async def test_rate_limit(conversation, buyer):
    socket, _ = await connect(conversation, buyer)
    for _ in range(consumers.RATE_LIMIT):
        await socket.send_json_to({"body": "hi"})
        assert "body" in await socket.receive_json_from()
    await socket.send_json_to({"body": "one too many"})
    assert "error" in await socket.receive_json_from()
    assert await Message.objects.acount() == consumers.RATE_LIMIT
    await socket.disconnect()


def log_out(user, client):
    client.logout()


def deactivate(user, client):
    User.objects.filter(pk=user.pk).update(is_active=False)


def change_password(user, client):
    user.set_password("something else")
    user.save()


@pytest.mark.parametrize("end_session", [log_out, deactivate, change_password])
async def test_cannot_send_after_session_ends(conversation, buyer, end_session):
    socket, client = await connect(conversation, buyer)
    await database_sync_to_async(end_session)(buyer, client)
    await socket.send_json_to({"body": "still here?"})
    await assert_closed(socket)
    assert not await Message.objects.aexists()


async def test_logged_out_socket_receives_nothing(conversation, buyer, seller):
    buyer_socket, client = await connect(conversation, buyer)
    seller_socket, _ = await connect(conversation, seller)
    await database_sync_to_async(client.logout)()
    await seller_socket.send_json_to({"body": "private"})
    await seller_socket.receive_json_from()
    await assert_closed(buyer_socket)
    await seller_socket.disconnect()


async def test_broadcast_goes_through_redis(conversation, buyer, seller, settings):
    settings.CHANNEL_LAYERS = {
        "default": {
            "BACKEND": "channels_redis.core.RedisChannelLayer",
            "CONFIG": {"hosts": [settings.REDIS_URL], "prefix": "test-chat"},
        }
    }
    buyer_socket, _ = await connect(conversation, buyer)
    seller_socket, _ = await connect(conversation, seller)
    await buyer_socket.send_json_to({"body": "over redis"})
    received = await seller_socket.receive_json_from(timeout=5)
    assert received["body"] == "over redis"
    assert msgpack.unpackb(msgpack.packb(received)) == received
    await buyer_socket.disconnect()
    await seller_socket.disconnect()
    await get_channel_layer().flush()
