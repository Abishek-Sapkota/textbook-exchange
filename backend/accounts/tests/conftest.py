import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from accounts.models import User

PASSWORD = "kagati-momo-4821"


@pytest.fixture(autouse=True)
def reset_throttles():
    cache.clear()


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def user(db):
    return User.objects.create_user("sita@example.com", PASSWORD, display_name="Sita")
