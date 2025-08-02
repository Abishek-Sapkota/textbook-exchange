import pytest
from kombu.exceptions import OperationalError

from catalog.models import Book, College, Course
from chat.models import Conversation
from listings import services
from listings.models import Listing, WantedBook
from listings.tasks import notify_wanted
from notifications.models import Notification

pytestmark = pytest.mark.django_db


def ids(response):
    assert response.status_code == 200
    return [item["id"] for item in response.data["results"]]


def new_listing(book, **extra):
    return {"book_id": book.pk, "condition": "good", "price_npr": 300} | extra


def test_create(client_for, seller, book):
    assert client_for().post("/api/listings/", new_listing(book)).status_code == 403
    response = client_for(seller).post("/api/listings/", new_listing(book, status="sold"))
    assert response.status_code == 201
    assert response.data["seller"]["id"] == seller.pk
    assert response.data["status"] == "active"
    assert "book_id" not in response.data


def test_wanted_users_are_notified(
    client_for, seller, book, make_user, django_capture_on_commit_callbacks
):
    any_price, enough, too_low = make_user(), make_user(), make_user()
    for user, limit in [(any_price, None), (enough, 300), (too_low, 299), (seller, None)]:
        WantedBook.objects.create(user=user, book=book, max_price_npr=limit)

    with django_capture_on_commit_callbacks(execute=True):
        response = client_for(seller).post("/api/listings/", new_listing(book))
    notify_wanted.delay(response.data["id"])

    sent = Notification.objects.values_list("user_id", "kind")
    assert sorted(sent) == [(any_price.pk, "wanted_match"), (enough.pk, "wanted_match")]


def test_broker_outage_does_not_fail_creation(
    client_for, seller, book, monkeypatch, django_capture_on_commit_callbacks
):
    def broker_down(*args, **kwargs):
        raise OperationalError("broker is down")

    monkeypatch.setattr(notify_wanted, "apply_async", broker_down)
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        response = client_for(seller).post("/api/listings/", new_listing(book))

    assert len(callbacks) == 1
    assert response.status_code == 201
    assert Listing.objects.count() == 1


def test_patch(client_for, listing, seller, buyer, book):
    url = f"/api/listings/{listing.pk}/"
    assert client_for().patch(url, {"price_npr": 1}).status_code == 403
    assert client_for(buyer).patch(url, {"price_npr": 1}).status_code == 403
    assert client_for(seller).patch(url, {"price_npr": -1}).status_code == 400
    assert client_for(seller).put(url, {}).status_code == 405

    other = Book.objects.create(title="Physics", authors="Someone")
    changes = {"price_npr": 250, "condition": "fair", "description": "Marked", "book_id": other.pk}
    response = client_for(seller).patch(url, changes | {"status": "sold"})
    assert response.status_code == 200
    listing.refresh_from_db()
    assert (listing.price_npr, listing.condition, listing.description) == (250, "fair", "Marked")
    assert (listing.book, listing.status) == (book, "active")

    services.reserve(listing.pk, buyer)
    assert client_for(seller).patch(url, {"price_npr": 1}).status_code == 409


def test_withdraw(client_for, listing, seller, buyer):
    url = f"/api/listings/{listing.pk}/withdraw/"
    assert client_for(buyer).post(url).status_code == 403
    response = client_for(seller).post(url)
    assert (response.status_code, response.data["status"]) == (200, "withdrawn")
    assert client_for(seller).post(url).status_code == 409
    # Now hidden from strangers, so it must not admit to existing.
    assert client_for(buyer).post(url).status_code == 404
    assert client_for(buyer).patch(f"/api/listings/{listing.pk}/", {}).status_code == 404


def test_who_can_see_an_inactive_listing(client_for, listing, seller, buyer, make_user):
    chatter, stranger = make_user(), make_user()
    url = f"/api/listings/{listing.pk}/"
    assert client_for().get(url).status_code == 200
    Conversation.objects.create(listing=listing, buyer=chatter)
    services.reserve(listing.pk, buyer)

    for user in (seller, buyer, chatter):
        assert client_for(user).get(url).status_code == 200
    assert client_for(stranger).get(url).status_code == 404
    assert client_for().get(url).status_code == 404


def test_mine_and_active_only(client_for, make_listing, seller, buyer):
    active, sold = make_listing(), make_listing(status="sold")
    assert ids(client_for(seller).get("/api/listings/")) == [active.pk]
    assert ids(client_for(seller).get("/api/listings/?mine=true")) == [sold.pk, active.pk]
    assert ids(client_for(buyer).get("/api/listings/?mine=true")) == []
    assert ids(client_for().get("/api/listings/?mine=true")) == []


def test_filters(client_for, make_listing, make_user, book):
    college = College.objects.create(name="Pulchowk", city="Lalitpur")
    first = Course.objects.create(program="BCT", semester=1, name="Maths I")
    third = Course.objects.create(program="BCT", semester=3, name="Maths III")
    second_bex = Course.objects.create(program="BEX", semester=1, name="Maths I")
    book.courses.set([first, third, second_bex])
    other = Book.objects.create(title="Physics", authors="Someone")
    maths = make_listing(price_npr=500, seller=make_user(college=college))
    physics = make_listing(book=other, price_npr=100, condition="worn")

    def found(query):
        return ids(client_for().get(f"/api/listings/?{query}"))

    assert found("search=mathem") == [maths.pk]
    assert found("search=978-0306406157") == [maths.pk]
    assert found(f"book={other.pk}") == [physics.pk]
    assert found(f"college={college.pk}") == [maths.pk]
    assert found("min_price=200") == [maths.pk]
    assert found("max_price=200") == [physics.pk]
    assert found("condition=worn") == [physics.pk]
    # Two of the book's courses are in semester 1: still listed once.
    assert found("semester=1") == [maths.pk]
    assert found(f"course={third.pk}&semester=3") == [maths.pk]
    # The book has this course and a semester 1 course, but not as the same one.
    assert found(f"course={third.pk}&semester=1") == []


def test_sort_by_price(client_for, make_listing):
    cheap, cheap_too, dear = (make_listing(price_npr=price) for price in (100, 100, 500))
    client = client_for()
    cheapest_first = [cheap_too.pk, cheap.pk, dear.pk]
    assert ids(client.get("/api/listings/")) == [dear.pk, cheap_too.pk, cheap.pk]
    assert ids(client.get("/api/listings/?sort=price")) == cheapest_first
    assert ids(client.get("/api/listings/?search=mathematics&sort=price")) == cheapest_first
    assert client.get("/api/listings/?sort=seller").status_code == 400


@pytest.mark.parametrize("size", [1, 8])
def test_list_query_count_does_not_grow(
    client_for, make_listing, make_user, django_assert_num_queries, size
):
    course = Course.objects.create(program="BCT", semester=1, name="Maths I")
    college = College.objects.create(name="Pulchowk", city="Lalitpur")
    for n in range(size):
        book = Book.objects.create(title=f"Book {n}", authors="Someone")
        book.courses.add(course)
        make_listing(book=book, seller=make_user(college=college))
    # count, listings with joins, courses
    with django_assert_num_queries(3):
        assert len(ids(client_for().get("/api/listings/"))) == size


def test_wanted_is_own_only(client_for, book, buyer, make_user):
    client, stranger = client_for(buyer), client_for(make_user())
    created = client.post("/api/wanted/", {"book_id": book.pk, "max_price_npr": 400})
    assert created.status_code == 201
    assert set(created.data) == {"id", "book", "max_price_npr", "created_at"}
    assert client.post("/api/wanted/", {"book_id": book.pk}).status_code == 400
    assert ids(client.get("/api/wanted/")) == [created.data["id"]]
    assert ids(stranger.get("/api/wanted/")) == []
    url = f"/api/wanted/{created.data['id']}/"
    assert stranger.delete(url).status_code == 404
    assert client.delete(url).status_code == 204
    assert client_for().get("/api/wanted/").status_code == 403
