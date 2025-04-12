import pytest
from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import Book
from listings.models import Listing
from notifications.models import Notification
from notifications.services import notify

pytestmark = pytest.mark.django_db

URL = "/api/notifications/"


def make_user(name):
    return User.objects.create_user(f"{name}@example.com", "pw", display_name=name)


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def listing():
    book = Book.objects.create(title="Engineering Mathematics", authors="Someone")
    return Listing.objects.create(
        seller=make_user("seller"), book=book, condition="good", price_npr=300
    )


def test_notify_only_once(listing):
    user = make_user("a")
    notify(user, "reserved", listing, "reservation-1")
    notify(user, "reserved", listing, "reservation-1")
    assert Notification.objects.count() == 1


def test_list_own_newest_first(listing):
    user, other = make_user("a"), make_user("b")
    notify(user, "reserved", listing, "one")
    notify(other, "reserved", listing, "two")
    notify(user, "cancelled", listing, "three")
    page = client_for(user).get(URL).data
    assert page["count"] == 2
    assert [n["kind"] for n in page["results"]] == ["cancelled", "reserved"]
    assert set(page["results"][0]) == {"id", "kind", "listing", "read_at", "created_at"}
    assert page["results"][0]["listing"]["id"] == listing.id


def test_read_marks_only_own_unread(listing):
    user, other = make_user("a"), make_user("b")
    old, _ = notify(user, "reserved", listing, "one")
    client = client_for(user)
    assert client.post(f"{URL}read/").status_code == 204
    old.refresh_from_db()
    first_read_at = old.read_at
    assert first_read_at

    notify(user, "cancelled", listing, "two")
    theirs, _ = notify(other, "reserved", listing, "three")
    assert client.post(f"{URL}read/").status_code == 204
    old.refresh_from_db()
    theirs.refresh_from_db()
    assert old.read_at == first_read_at
    assert theirs.read_at is None
    assert not Notification.objects.filter(user=user, read_at=None).exists()


def test_anonymous_is_refused():
    client = APIClient()
    assert client.get(URL).status_code == 403
    assert client.post(f"{URL}read/").status_code == 403
