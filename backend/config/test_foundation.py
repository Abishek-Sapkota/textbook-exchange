import pytest
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.models import User
from catalog.models import Book
from listings.models import Listing, Reservation

pytestmark = pytest.mark.django_db


def test_no_missing_migrations():
    call_command("makemigrations", check=True, dry_run=True)


def test_email_is_unique_ignoring_case():
    User.objects.create_user("Student@example.com", "x", display_name="A")
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create(email="STUDENT@example.com", display_name="B")


def test_database_refuses_a_second_hold():
    seller, one, two = (
        User.objects.create_user(f"{n}@example.com", "x", display_name=n) for n in ("s", "a", "b")
    )
    book = Book.objects.create(title="Engineering Mathematics", authors="Someone")
    listing = Listing.objects.create(seller=seller, book=book, condition="good", price_npr=300)
    Reservation.objects.create(listing=listing, buyer=one, expires_at=timezone.now())
    with pytest.raises(IntegrityError), transaction.atomic():
        Reservation.objects.create(listing=listing, buyer=two, expires_at=timezone.now())
