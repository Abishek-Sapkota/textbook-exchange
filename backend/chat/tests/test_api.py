from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from django.db import connection, connections
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from chat.models import Conversation, Message
from listings.models import Listing, Reservation

from .conftest import client_for, make_user

pytestmark = pytest.mark.django_db

URL = "/api/conversations/"


def start(user, listing_id):
    return client_for(user).post(URL, {"listing_id": listing_id}, format="json")


def test_start_then_return_existing(listing, buyer):
    first = start(buyer, listing.id)
    second = start(buyer, listing.id)
    assert (first.status_code, second.status_code) == (201, 200)
    assert first.data["id"] == second.data["id"]
    assert first.data["buyer"]["id"] == buyer.id
    assert first.data["listing"]["id"] == listing.id
    assert first.data["last_message"] is None
    assert "email" not in first.data["buyer"]


def test_client_cannot_choose_the_buyer(listing, buyer, outsider):
    response = client_for(buyer).post(
        URL, {"listing_id": listing.id, "buyer": outsider.id, "buyer_id": outsider.id}
    )
    assert response.data["buyer"]["id"] == buyer.id


def test_own_listing_is_refused(listing, seller):
    assert start(seller, listing.id).status_code == 400
    assert not Conversation.objects.exists()


@pytest.mark.parametrize("listing_id", [999999, 10**30])
def test_unknown_listing(buyer, listing_id):
    assert start(buyer, listing_id).status_code == 404


@pytest.mark.parametrize("body", [{}, {"listing_id": "abc"}])
def test_invalid_listing_id(buyer, body):
    assert client_for(buyer).post(URL, body, format="json").status_code == 400


@pytest.mark.parametrize("status", ["reserved", "sold", "withdrawn"])
def test_inactive_listing_is_hidden_from_strangers(listing, buyer, status):
    Listing.objects.filter(pk=listing.pk).update(status=status)
    assert start(buyer, listing.id).status_code == 404
    assert not Conversation.objects.exists()


@pytest.mark.parametrize(
    "status, expected", [("held", 201), ("completed", 201), ("cancelled", 400), ("expired", 400)]
)
def test_reservation_holder_on_inactive_listing(listing, buyer, status, expected):
    Listing.objects.filter(pk=listing.pk).update(status="reserved")
    Reservation.objects.create(
        listing=listing, buyer=buyer, status=status, expires_at=timezone.now() + timedelta(days=1)
    )
    assert start(buyer, listing.id).status_code == expected


def test_existing_conversation_survives_withdrawal(conversation, buyer):
    Listing.objects.filter(pk=conversation.listing_id).update(status="withdrawn")
    assert start(buyer, conversation.listing_id).status_code == 200


def test_anonymous_is_refused(conversation):
    client = APIClient()
    assert client.get(URL).status_code == 403
    assert client.post(URL, {"listing_id": conversation.listing_id}).status_code == 403
    assert client.get(f"{URL}{conversation.id}/messages/").status_code == 403


def test_list_shows_only_own_conversations(conversation, buyer, seller, outsider):
    for user, count in [(buyer, 1), (seller, 1), (outsider, 0)]:
        assert client_for(user).get(URL).data["count"] == count


def test_list_is_ordered_by_latest_activity(conversation, listing, seller):
    newer = Conversation.objects.create(listing=listing, buyer=make_user("second"))
    client = client_for(seller)
    assert [c["id"] for c in client.get(URL).data["results"]] == [newer.id, conversation.id]

    Message.objects.create(conversation=conversation, sender=seller, body="first")
    Message.objects.create(conversation=conversation, sender=seller, body="latest")
    results = client.get(URL).data["results"]
    assert [c["id"] for c in results] == [conversation.id, newer.id]
    assert results[0]["last_message"]["body"] == "latest"
    assert results[1]["last_message"] is None


def test_list_query_count_does_not_grow(listing, seller):
    def add_conversation(n):
        other = make_user(f"buyer{n}")
        chat = Conversation.objects.create(listing=listing, buyer=other)
        Message.objects.create(conversation=chat, sender=other, body="hi")

    def count_queries():
        with CaptureQueriesContext(connection) as queries:
            assert client_for(seller).get(URL).status_code == 200
        return len(queries)

    add_conversation(0)
    one = count_queries()
    for n in range(1, 6):
        add_conversation(n)
    assert count_queries() == one


def test_messages_are_newest_first_and_paginated(conversation, buyer, seller):
    for n in range(25):
        Message.objects.create(conversation=conversation, sender=buyer, body=str(n))
    url = f"{URL}{conversation.id}/messages/"
    for user in (buyer, seller):
        page = client_for(user).get(url).data
        assert page["count"] == 25
        assert [m["body"] for m in page["results"][:2]] == ["24", "23"]
        assert len(page["results"]) == 20 and page["next"]


def test_outsider_gets_404_for_messages(conversation, outsider):
    client = client_for(outsider)
    assert client.get(f"{URL}{conversation.id}/messages/").status_code == 404
    assert client.get(f"{URL}999999/messages/").status_code == 404


@pytest.mark.django_db(transaction=True)
def test_simultaneous_starts_create_one_conversation(listing, buyer):
    workers = 6
    barrier = Barrier(workers)

    def attempt(_):
        try:
            barrier.wait()
            return start(buyer, listing.id).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(workers) as pool:
        statuses = sorted(pool.map(attempt, range(workers)))
    assert statuses == [200] * (workers - 1) + [201]
    assert Conversation.objects.count() == 1
