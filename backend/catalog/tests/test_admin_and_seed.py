import pytest
from django.core.management import call_command

from catalog.admin import BookForm
from catalog.models import Book, College, Course

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("model", ["college", "course", "book"])
def test_admin_pages_load(admin_client, model):
    assert admin_client.get(f"/admin/catalog/{model}/").status_code == 200
    assert admin_client.get(f"/admin/catalog/{model}/add/").status_code == 200


@pytest.mark.parametrize("entered, stored", [("978-0-306-40615-7", "9780306406157"), ("", None)])
def test_admin_form_stores_normalised_isbn(entered, stored):
    form = BookForm({"title": "T", "authors": "A", "isbn13": entered})
    assert form.is_valid(), form.errors
    assert form.save().isbn13 == stored


def test_admin_form_rejects_bad_isbn():
    form = BookForm({"title": "T", "authors": "A", "isbn13": "9780306406158"})
    assert "isbn13" in form.errors


def test_seed_catalog_is_idempotent():
    def counts():
        return [
            College.objects.count(),
            Course.objects.count(),
            Book.objects.count(),
            Book.courses.through.objects.count(),
        ]

    call_command("seed_catalog")
    first = counts()
    call_command("seed_catalog")
    assert counts() == first
    assert all(first)
    assert not Book.objects.exclude(isbn13=None).exists()
