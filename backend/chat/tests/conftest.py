import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import Book
from chat.models import Conversation
from listings.models import Listing


def make_user(name):
    return User.objects.create_user(f"{name}@example.com", "pw", display_name=name)


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture(autouse=True)
def reset_rate_limits():
    cache.clear()


@pytest.fixture
def seller():
    return make_user("seller")


@pytest.fixture
def buyer():
    return make_user("buyer")


@pytest.fixture
def outsider():
    return make_user("outsider")


@pytest.fixture
def book():
    return Book.objects.create(title="Engineering Mathematics", authors="Someone")


@pytest.fixture
def listing(seller, book):
    return Listing.objects.create(seller=seller, book=book, condition="good", price_npr=300)


@pytest.fixture
def conversation(listing, buyer):
    return Conversation.objects.create(listing=listing, buyer=buyer)
