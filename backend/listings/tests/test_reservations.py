from datetime import timedelta

import pytest
from django.utils import timezone

from listings import services
from listings.models import Listing, Reservation
from listings.tasks import expire_reservations
from notifications.models import Notification

pytestmark = pytest.mark.django_db


@pytest.fixture
def committed(django_capture_on_commit_callbacks):
    """Run on_commit callbacks, which a test transaction would otherwise drop."""
    return lambda: django_capture_on_commit_callbacks(execute=True)


def make_overdue(reservation):
    Reservation.objects.filter(pk=reservation.pk).update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )


def state(reservation):
    reservation.refresh_from_db()
    reservation.listing.refresh_from_db()
    return reservation.status, reservation.listing.status


def notes():
    return sorted(Notification.objects.values_list("user_id", "kind"))


def test_reserve(client_for, listing, buyer, seller, committed, settings):
    settings.RESERVATION_HOLD_HOURS = 5
    with committed():
        response = client_for(buyer).post(f"/api/listings/{listing.pk}/reserve/")

    assert response.status_code == 201
    assert set(response.data) == {"id", "listing", "buyer", "status", "expires_at", "created_at"}
    assert response.data["listing"]["status"] == "reserved"
    hold = Reservation.objects.get().expires_at - timezone.now()
    assert timedelta(hours=4, minutes=59) < hold <= timedelta(hours=5)
    assert notes() == [(seller.pk, "reserved")]


def test_reserve_refusals(client_for, make_listing, seller, buyer, make_user):
    listing = make_listing()
    url = f"/api/listings/{listing.pk}/reserve/"
    assert client_for().post(url).status_code == 403
    assert client_for(seller).post(url).status_code == 400
    assert client_for(buyer).post("/api/listings/999999/reserve/").status_code == 404
    assert client_for(buyer).post(url).status_code == 201
    assert client_for(make_user()).post(url).status_code == 409
    for status in ("sold", "withdrawn"):
        other = make_listing(status=status)
        assert client_for(buyer).post(f"/api/listings/{other.pk}/reserve/").status_code == 409


def test_reserving_over_an_overdue_hold(listing, buyer, seller, make_user, committed):
    old = services.reserve(listing.pk, buyer)
    make_overdue(old)
    newcomer = make_user()
    with committed():
        new = services.reserve(listing.pk, newcomer)

    assert state(old) == ("expired", "reserved")
    assert state(new) == ("held", "reserved")
    assert notes() == sorted(
        [(buyer.pk, "expired"), (seller.pk, "expired"), (seller.pk, "reserved")]
    )


@pytest.mark.parametrize("who", ["buyer", "seller"])
def test_cancel_tells_the_other_party(client_for, listing, buyer, seller, committed, who):
    reservation = services.reserve(listing.pk, buyer)
    actor, other = (buyer, seller) if who == "buyer" else (seller, buyer)
    url = f"/api/reservations/{reservation.pk}/cancel/"
    with committed():
        assert client_for(actor).post(url).status_code == 200

    assert state(reservation) == ("cancelled", "active")
    assert notes() == [(other.pk, "cancelled")]
    assert client_for(actor).post(url).status_code == 409


def test_complete(client_for, listing, buyer, seller, committed):
    reservation = services.reserve(listing.pk, buyer)
    url = f"/api/reservations/{reservation.pk}/complete/"
    assert client_for(buyer).post(url).status_code == 403
    with committed():
        assert client_for(seller).post(url).status_code == 200

    assert state(reservation) == ("completed", "sold")
    assert notes() == [(buyer.pk, "completed")]
    assert client_for(seller).post(url).status_code == 409
    assert client_for(seller).post(f"/api/reservations/{reservation.pk}/cancel/").status_code == 409


def test_strangers_get_404(client_for, listing, buyer, make_user):
    reservation = services.reserve(listing.pk, buyer)
    stranger = client_for(make_user())
    for action in ("cancel", "complete"):
        assert stranger.post(f"/api/reservations/{reservation.pk}/{action}/").status_code == 404
    assert state(reservation) == ("held", "reserved")


def test_overdue_hold_cannot_be_completed_and_stays_expired(
    client_for, listing, buyer, seller, committed
):
    reservation = services.reserve(listing.pk, buyer)
    make_overdue(reservation)
    with committed():
        response = client_for(seller).post(f"/api/reservations/{reservation.pk}/complete/")

    assert response.status_code == 409
    assert state(reservation) == ("expired", "active")
    assert notes() == sorted([(buyer.pk, "expired"), (seller.pk, "expired")])


def test_expiry_task_works_through_batches(make_listing, buyer, committed):
    overdue = [services.reserve(make_listing().pk, buyer) for _ in range(5)]
    for reservation in overdue:
        make_overdue(reservation)
    fresh = services.reserve(make_listing().pk, buyer)

    assert services.expire_due(batch_size=2) == 5
    with committed():
        expire_reservations.delay()

    assert [state(r) for r in overdue] == [("expired", "active")] * 5
    assert state(fresh) == ("held", "reserved")


def test_reservation_list_is_own_only(client_for, make_listing, buyer, seller, make_user):
    services.reserve(make_listing().pk, buyer)
    for user, role, expected in [
        (buyer, "buyer", 1),
        (buyer, "seller", 0),
        (seller, "seller", 1),
        (seller, "buyer", 0),
        (buyer, "", 1),
        (make_user(), "", 0),
    ]:
        response = client_for(user).get("/api/reservations/", {"role": role})
        assert response.data["count"] == expected
    assert client_for(buyer).get("/api/reservations/", {"role": "x"}).status_code == 400
    assert client_for().get("/api/reservations/").status_code == 403


def test_reservation_list_query_count_does_not_grow(
    client_for, make_listing, buyer, django_assert_num_queries
):
    for _ in range(5):
        services.reserve(make_listing().pk, buyer)
    # count, reservations with joins, courses
    with django_assert_num_queries(3):
        client_for(buyer).get("/api/reservations/")
    assert Listing.objects.filter(status="reserved").count() == 5
