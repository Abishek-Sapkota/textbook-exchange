import pytest
from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import Book, College, Course
from catalog.serializers import BookSerializer

pytestmark = pytest.mark.django_db

ISBN = "9780306406157"


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def member(client):
    client.force_authenticate(User.objects.create_user("a@example.com", "x", display_name="A"))
    return client


def make_book(title, *courses, **fields):
    book = Book.objects.create(title=title, authors="Someone", **fields)
    book.courses.set(courses)
    return book


def make_course(program, semester, name="Maths"):
    return Course.objects.create(program=program, semester=semester, name=name)


def titles(client, **params):
    response = client.get("/api/books/", params)
    assert response.status_code == 200
    return [book["title"] for book in response.data["results"]]


def test_colleges_and_courses_are_public_arrays(client):
    College.objects.create(name="Pulchowk Campus", city="Lalitpur")
    make_course("BCA", 1)
    assert client.get("/api/colleges/").data[0]["city"] == "Lalitpur"
    assert client.get("/api/courses/").data[0]["program"] == "BCA"


def test_search_tolerates_typos_and_orders_by_relevance(client):
    make_book("Advanced Engineering Mathematical Methods")
    make_book("Engineering Mathematics")
    make_book("Financial Accounting")
    assert titles(client, search="enginering mathmatics")[0] == "Engineering Mathematics"
    assert "Financial Accounting" not in titles(client, search="enginering mathmatics")
    assert titles(client, search="acounting") == ["Financial Accounting"]
    assert titles(client, search="zzzzqq") == []


@pytest.mark.parametrize("search", [ISBN, "978-0-306-40615-7", "978 0306 406157"])
def test_search_by_isbn(client, search):
    make_book("Physics", isbn13=ISBN)
    make_book("Chemistry")
    assert titles(client, search=search) == ["Physics"]


def test_course_filters_do_not_duplicate_books(client):
    first = make_course("BCA", 1, "Maths")
    second = make_course("BCA", 1, "Statistics")
    make_book("Mathematics", first, second)
    make_book("Other", make_course("BBA", 2))
    for params in ({"semester": 1}, {"program": "bca"}, {"program": "BCA", "semester": 1}):
        response = client.get("/api/books/", params)
        assert response.data["count"] == 1
        assert len(response.data["results"][0]["courses"]) == 2
    assert titles(client, course=first.pk) == ["Mathematics"]
    assert titles(client, program="BCA", search="mathematics") == ["Mathematics"]


def test_semester_and_program_must_match_the_same_course(client):
    make_book("Mathematics", make_course("BCA", 1), make_course("BBA", 3))
    assert titles(client, program="BCA", semester=3) == []
    assert titles(client, program="BBA", semester=3) == ["Mathematics"]


def test_blank_filters_are_ignored(client):
    make_book("Mathematics")
    assert titles(client, search="", course="", semester="", program="") == ["Mathematics"]


@pytest.mark.parametrize("params", [{"course": "abc"}, {"semester": "99"}, {"course": "9" * 30}])
def test_bad_filters_are_400(client, params):
    assert client.get("/api/books/", params).status_code == 400


def test_list_query_count_does_not_grow(client, django_assert_num_queries):
    course = make_course("BCA", 1)
    for number in range(5):
        make_book(f"Book {number}", course)
    # count, books, courses
    with django_assert_num_queries(3):
        client.get("/api/books/")
    with django_assert_num_queries(3):
        client.get("/api/books/", {"search": "book", "program": "BCA", "semester": 1})


def test_anonymous_cannot_add_books(client):
    response = client.post("/api/books/", {"title": "T", "authors": "A"})
    assert response.status_code == 403


def test_create_book_normalises_isbn(member):
    course = make_course("BCA", 1)
    response = member.post(
        "/api/books/",
        {"title": "T", "authors": "A", "isbn13": "978-0-306-40615-7", "course_ids": [course.pk]},
        format="json",
    )
    assert response.status_code == 201
    assert response.data["isbn13"] == ISBN
    assert response.data["courses"][0]["id"] == course.pk
    assert set(response.data) == {"id", "title", "authors", "edition", "isbn13", "courses"}


@pytest.mark.parametrize("isbn", ["", " - ", None])
def test_blank_isbn_becomes_null(member, isbn):
    for title in ("One", "Two"):
        response = member.post(
            "/api/books/", {"title": title, "authors": "A", "isbn13": isbn}, format="json"
        )
        assert response.status_code == 201
    assert Book.objects.filter(isbn13__isnull=True).count() == 2


@pytest.mark.parametrize("isbn", ["9780306406158", "123", "97803064O6157", "²" * 13])
def test_invalid_isbn_is_rejected(member, isbn):
    response = member.post("/api/books/", {"title": "T", "authors": "A", "isbn13": isbn})
    assert response.status_code == 400
    assert "isbn13" in response.data


def test_duplicate_isbn_is_rejected(member):
    make_book("Physics", isbn13=ISBN)
    response = member.post("/api/books/", {"title": "T", "authors": "A", "isbn13": ISBN})
    assert response.status_code == 400
    assert "isbn13" in response.data


def test_duplicate_isbn_race_is_rejected(member, monkeypatch):
    make_book("Physics", isbn13=ISBN)
    monkeypatch.setattr(BookSerializer, "validate_isbn13", lambda self, value: value)
    response = member.post("/api/books/", {"title": "T", "authors": "A", "isbn13": ISBN})
    assert response.status_code == 400
    assert "isbn13" in response.data
