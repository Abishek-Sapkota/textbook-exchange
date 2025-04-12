import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import Book, Course
from listings.models import Listing

pytestmark = pytest.mark.django_db


def test_api_docs_generate_without_warnings():
    call_command("spectacular", "--file", "/dev/null", "--fail-on-warn")


@pytest.fixture
def physics():
    seller = User.objects.create_user("s@example.com", "x", display_name="S")
    listings = {}
    for title, program in (("Engineering Physics", "BE Civil"), ("Business Law", "BBA")):
        book = Book.objects.create(title=title, authors="A")
        book.courses.add(Course.objects.create(program=program, semester=1, name=title))
        listings[title] = Listing.objects.create(
            seller=seller, book=book, condition="good", price_npr=200
        )
    return listings["Engineering Physics"]


@pytest.mark.parametrize("query", ["physcis", "phy", "PHYSICS", "enginering physics"])
@pytest.mark.parametrize("path", ["books", "listings"])
def test_search_forgives_typos(physics, path, query):
    results = APIClient().get(f"/api/{path}/", {"search": query}).json()["results"]
    titles = [r["title"] if path == "books" else r["book"]["title"] for r in results]
    assert titles == ["Engineering Physics"]


def test_program_and_semester_filter_listings(physics):
    get = APIClient().get
    match = get("/api/listings/", {"program": "be civil", "semester": 1}).json()
    assert [r["id"] for r in match["results"]] == [physics.pk]
    assert get("/api/listings/", {"program": "be civil", "semester": 2}).json()["count"] == 0
