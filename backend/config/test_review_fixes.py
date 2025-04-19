"""Regression tests for problems found in review."""

import importlib

import pytest
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.core.cache import cache
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from accounts.serializers import MeSerializer
from catalog.models import Book
from chat import consumers
from chat.models import Conversation, Message
from listings import services
from listings.models import Listing, Reservation
from listings.tasks import expire_reservations

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def reset_throttles():
    cache.clear()


def make_user(name):
    return User.objects.create_user(f"{name}@example.com", "pw", display_name=name)


@pytest.fixture
def seller():
    return make_user("seller")


@pytest.fixture
def buyer():
    return make_user("buyer")


@pytest.fixture
def make_listing(seller):
    book = Book.objects.create(title="Engineering Physics", authors="A")
    return lambda: Listing.objects.create(seller=seller, book=book, condition="good", price_npr=200)


def test_listing_is_freed_when_the_buyer_account_is_deleted(make_listing, buyer):
    listing = make_listing()
    services.reserve(listing.pk, buyer)
    buyer.delete()
    expire_reservations()
    listing.refresh_from_db()
    assert listing.status == "active"


def test_orphaned_listing_can_be_reserved_before_the_task_runs(make_listing, buyer):
    listing = make_listing()
    services.reserve(listing.pk, buyer)
    buyer.delete()
    assert services.reserve(listing.pk, make_user("next")).status == "held"


def test_release_leaves_real_holds_alone(make_listing, buyer):
    listing = make_listing()
    services.reserve(listing.pk, buyer)
    expire_reservations()
    listing.refresh_from_db()
    assert listing.status == "reserved"


def test_a_buyer_cannot_hoard_books(make_listing, buyer, settings):
    for _ in range(settings.MAX_HOLDS_PER_BUYER):
        services.reserve(make_listing().pk, buyer)
    client = APIClient()
    client.force_authenticate(buyer)
    assert client.post(f"/api/listings/{make_listing().pk}/reserve/").status_code == 400


def test_login_limit_is_shared_by_all_accounts_on_one_address(buyer):
    codes = []
    for n in range(3):
        client = APIClient()
        client.force_login(make_user(f"attacker{n}"))
        body = {"email": buyer.email, "password": "wrong"}
        codes += [client.post("/api/auth/login/", body).status_code for _ in range(5)]
    assert codes == [400] * 10 + [429] * 5


def test_admin_login_is_throttled():
    client = Client()
    body = {"username": "a@example.com", "password": "wrong"}
    codes = [client.post("/admin/login/", body).status_code for _ in range(11)]
    assert codes == [200] * 10 + [429]


def test_admin_login_still_works():
    User.objects.create_superuser("admin@example.com", "pw", display_name="Admin")
    body = {"username": "admin@example.com", "password": "pw", "next": "/admin/"}
    response = Client().post("/admin/login/", body)
    assert (response.status_code, response.url) == (302, "/admin/")


def test_profile_edit_does_not_undo_a_password_change(buyer):
    stale = User.objects.get(pk=buyer.pk)
    buyer.set_password("new-password")
    buyer.is_active = False
    buyer.save()
    serializer = MeSerializer(stale, data={"display_name": "New"}, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    buyer.refresh_from_db()
    assert buyer.display_name == "New"
    assert buyer.check_password("new-password") and not buyer.is_active


@pytest.mark.parametrize("path", ["/api/auth/login/", "/api/books/"])
def test_deeply_nested_json_is_a_bad_request(path, buyer):
    client = APIClient(raise_request_exception=False)
    if path != "/api/auth/login/":
        client.force_authenticate(buyer)
    response = client.post(path, "[" * 100_000, content_type="application/json")
    assert response.status_code == 400


def test_overlong_listing_search_is_refused():
    assert APIClient().get("/api/listings/", {"search": "a" * 201}).status_code == 400


def test_admin_edit_does_not_overwrite_status(make_listing, buyer, monkeypatch):
    admin = User.objects.create_superuser("admin@example.com", "pw", display_name="Admin")
    client = Client()
    client.force_login(admin)
    listing = make_listing()
    from listings.admin import ListingAdmin

    save = ListingAdmin.save_model

    def reserve_first(self, *args):
        services.reserve(listing.pk, buyer)
        save(self, *args)

    monkeypatch.setattr(ListingAdmin, "save_model", reserve_first)
    body = {
        "seller": listing.seller_id,
        "book": listing.book_id,
        "condition": "good",
        "price_npr": 150,
        "description": "",
    }
    assert client.post(f"/admin/listings/listing/{listing.pk}/change/", body).status_code == 302
    listing.refresh_from_db()
    assert (listing.price_npr, listing.status) == (150, "reserved")


def expire(reservation):
    Reservation.objects.filter(pk=reservation.pk).update(expires_at=timezone.now())
    services.expire_due()


@pytest.mark.parametrize(
    "change",
    [
        lambda r: services.cancel(r.pk, r.buyer),
        lambda r: services.complete(r.pk, r.listing.seller),
        expire,
    ],
    ids=["cancel", "complete", "expire"],
)
def test_the_listing_is_always_locked_first(make_listing, buyer, change):
    reservation = services.reserve(make_listing().pk, buyer)
    with CaptureQueriesContext(
        connection,
    ) as queries:
        change(reservation)
    locks = [q["sql"] for q in queries if "FOR UPDATE" in q["sql"]]
    assert ['FROM "listings_listing"' in sql for sql in locks] == [True, False]


def test_database_url_options_are_kept(monkeypatch):
    from config.settings import base

    with monkeypatch.context() as patch:
        patch.setenv("DATABASE_URL", "postgres://u:p@host/db?sslmode=require")
        options = importlib.reload(base).DATABASES["default"]["OPTIONS"]
    importlib.reload(base)
    assert options["sslmode"] == "require"
    assert "word_similarity_threshold" in options["options"]


def chat_socket(client, conversation, origin):
    from config.asgi import application

    cookie = f"sessionid={client.cookies['sessionid'].value}".encode()
    headers = [(b"cookie", cookie), (b"origin", origin), (b"host", b"testserver")]
    return WebsocketCommunicator(application, f"/ws/conversations/{conversation.pk}/", headers)


@pytest.fixture
def conversation(make_listing, buyer):
    return Conversation.objects.create(listing=make_listing(), buyer=buyer)


@pytest.mark.django_db(transaction=True)
async def test_websocket_refuses_other_websites(conversation, buyer):
    client = Client()
    await database_sync_to_async(client.force_login)(buyer)
    for origin, accepted in ((b"http://evil.example", False), (b"http://testserver", True)):
        socket = chat_socket(client, conversation, origin)
        assert (await socket.connect())[0] is accepted
        await socket.disconnect()


@pytest.mark.django_db(transaction=True)
async def test_chat_limit_is_shared_by_all_sockets_of_a_user(conversation, buyer):
    client = Client()
    await database_sync_to_async(client.force_login)(buyer)
    for _ in range(3):
        socket = chat_socket(client, conversation, b"http://testserver")
        assert (await socket.connect())[0]
        for _ in range(5):
            await socket.send_json_to({"body": "hi"})
            await socket.receive_json_from()
        await socket.disconnect()
    assert await database_sync_to_async(Message.objects.count)() == consumers.RATE_LIMIT
