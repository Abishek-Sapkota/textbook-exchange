import pytest
from rest_framework.test import APIClient

from accounts.models import User
from accounts.serializers import RegisterSerializer
from catalog.models import College

from .conftest import PASSWORD

pytestmark = pytest.mark.django_db


def registration(**changes):
    return {"email": "ram@example.com", "password": PASSWORD, "display_name": "Ram", **changes}


def test_csrf_endpoint_sets_cookie(client):
    response = client.get("/api/auth/csrf/")
    assert response.status_code == 204
    assert "csrftoken" in response.cookies


def test_register_logs_in_and_returns_me(client):
    college = College.objects.create(name="Pulchowk Campus", city="Lalitpur")
    response = client.post(
        "/api/auth/register/", registration(email="Ram@Example.com", college_id=college.pk)
    )
    assert response.status_code == 201
    assert response.data["email"] == "ram@example.com"
    assert response.data["college"]["name"] == "Pulchowk Campus"
    assert set(response.data) == {"id", "display_name", "college", "email"}
    assert client.get("/api/auth/me/").status_code == 200
    assert User.objects.get().check_password(PASSWORD)


@pytest.mark.parametrize("password", ["short1", "password123", "839201746512", "ramesh@example"])
def test_register_runs_password_validators(client, password):
    response = client.post(
        "/api/auth/register/", registration(email="ramesh@example.com", password=password)
    )
    assert response.status_code == 400
    assert "password" in response.data
    assert not User.objects.exists()


@pytest.mark.parametrize("email", ["sita@example.com", "SITA@Example.COM"])
def test_register_duplicate_email(client, user, email):
    response = client.post("/api/auth/register/", registration(email=email))
    assert response.status_code == 400
    assert "email" in response.data


def test_register_duplicate_email_race(client, user, monkeypatch):
    # Skip the lookup, as if the other account appeared just after it.
    monkeypatch.setattr(RegisterSerializer, "validate_email", lambda self, value: value)
    response = client.post("/api/auth/register/", registration(email="SITA@example.com"))
    assert response.status_code == 400
    assert "email" in response.data
    assert User.objects.count() == 1


def test_login_and_logout(client, user):
    response = client.post("/api/auth/login/", {"email": "SITA@example.com", "password": PASSWORD})
    assert response.status_code == 200
    assert response.data["email"] == user.email
    assert client.post("/api/auth/logout/").status_code == 204
    assert client.get("/api/auth/me/").status_code == 403


def test_login_errors_do_not_reveal_accounts(client, user):
    wrong = client.post("/api/auth/login/", {"email": user.email, "password": "nope"})
    unknown = client.post("/api/auth/login/", {"email": "no@example.com", "password": "nope"})
    user.is_active = False
    user.save()
    inactive = client.post("/api/auth/login/", {"email": user.email, "password": PASSWORD})
    assert wrong.status_code == unknown.status_code == inactive.status_code == 400
    assert wrong.data == unknown.data == inactive.data


@pytest.mark.parametrize("path", ["/api/auth/login/", "/api/auth/register/"])
def test_anonymous_posts_need_a_csrf_token(user, path):
    client = APIClient(enforce_csrf_checks=True)
    body = registration() if "register" in path else {"email": user.email, "password": PASSWORD}

    refused = client.post(path, body)
    assert refused.status_code == 403
    assert "CSRF" in refused.data["detail"]
    assert User.objects.count() == 1
    assert "_auth_user_id" not in client.session

    client.get("/api/auth/csrf/")
    token = client.cookies["csrftoken"].value
    assert client.post(path, body, HTTP_X_CSRFTOKEN=token).status_code in (200, 201)


def test_login_is_throttled(client, user):
    body = {"email": user.email, "password": "nope"}
    for _ in range(10):
        assert client.post("/api/auth/login/", body).status_code == 400
    assert client.post("/api/auth/login/", body).status_code == 429


def test_register_is_throttled(client):
    for _ in range(10):
        assert client.post("/api/auth/register/", {}).status_code == 400
    assert client.post("/api/auth/register/", {}).status_code == 429
