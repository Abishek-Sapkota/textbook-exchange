from itertools import count

import pytest
from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import Book
from listings.models import Listing


@pytest.fixture
def make_user(db):
    numbers = count()

    def make(**extra):
        n = next(numbers)
        return User.objects.create_user(f"user{n}@example.com", "x", display_name=f"U{n}", **extra)

    return make


@pytest.fixture
def book(db):
    return Book.objects.create(
        title="Engineering Mathematics", authors="Someone", isbn13="9780306406157"
    )


@pytest.fixture
def seller(make_user):
    return make_user()


@pytest.fixture
def buyer(make_user):
    return make_user()


@pytest.fixture
def make_listing(seller, book):
    def make(**extra):
        fields = {"seller": seller, "book": book, "condition": "good", "price_npr": 300}
        return Listing.objects.create(**(fields | extra))

    return make


@pytest.fixture
def listing(make_listing):
    return make_listing()


@pytest.fixture
def client_for():
    def make(user=None):
        client = APIClient()
        if user:
            client.force_authenticate(user)
        return client

    return make
