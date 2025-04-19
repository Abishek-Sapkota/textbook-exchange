"""Real races: each thread has its own database connection and transaction."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from django.db import connections
from django.utils import timezone

from listings import services
from listings.models import Listing, Reservation
from notifications.models import Notification

pytestmark = pytest.mark.django_db(transaction=True)


def race(*calls):
    """Start all calls at the same moment. Returns "ok" or "conflict" for each."""
    barrier = Barrier(len(calls), timeout=30)

    def run(call):
        try:
            barrier.wait()
            call()
            return "ok"
        except services.Conflict:
            return "conflict"
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        return list(pool.map(run, calls))


def test_twenty_buyers_one_listing(listing, make_user):
    buyers = [make_user() for _ in range(20)]

    results = race(*(lambda b=b: services.reserve(listing.pk, b) for b in buyers))

    assert sorted(results) == ["conflict"] * 19 + ["ok"]
    listing.refresh_from_db()
    assert listing.status == "reserved"
    reservation = Reservation.objects.get()
    assert reservation.status == "held"
    assert reservation.buyer == buyers[results.index("ok")]
    assert Notification.objects.count() == 1


def test_complete_against_cancel(listing, buyer, seller):
    reservation = services.reserve(listing.pk, buyer)

    results = race(
        lambda: services.complete(reservation.pk, seller),
        lambda: services.cancel(reservation.pk, buyer),
    )

    assert sorted(results) == ["conflict", "ok"]
    listing.refresh_from_db()
    reservation.refresh_from_db()
    expected = ("completed", "sold") if results[0] == "ok" else ("cancelled", "active")
    assert (reservation.status, listing.status) == expected


def test_reserve_against_withdraw(listing, buyer, seller):
    results = race(
        lambda: services.reserve(listing.pk, buyer),
        lambda: services.withdraw(listing.pk, seller),
    )

    assert sorted(results) == ["conflict", "ok"]
    listing.refresh_from_db()
    held = Reservation.objects.filter(status="held").count()
    assert (listing.status, held) == (("reserved", 1) if results[0] == "ok" else ("withdrawn", 0))


def test_two_expiry_runs_at_once(make_listing, buyer, seller, settings):
    settings.MAX_HOLDS_PER_BUYER = 10
    listings = [make_listing() for _ in range(10)]
    for listing in listings:
        services.reserve(listing.pk, buyer)
    Reservation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    counts = []

    results = race(*[lambda: counts.append(services.expire_due(batch_size=3))] * 2)

    assert results == ["ok", "ok"]
    assert sum(counts) == 10
    assert set(Reservation.objects.values_list("status", flat=True)) == {"expired"}
    assert set(Listing.objects.values_list("status", flat=True)) == {"active"}
    assert Notification.objects.filter(kind="expired").count() == 20
