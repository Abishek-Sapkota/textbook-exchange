import pytest
from rest_framework.test import APIClient

from catalog.models import College

from .conftest import PASSWORD

pytestmark = pytest.mark.django_db


def log_in(client, password=PASSWORD):
    return client.post("/api/auth/login/", {"email": "sita@example.com", "password": password})


def test_me_requires_login(client):
    assert client.get("/api/auth/me/").status_code == 403
    assert client.patch("/api/auth/me/", {"display_name": "X"}).status_code == 403


def test_patch_changes_profile_and_leaves_password_working(client, user):
    college = College.objects.create(name="Thapathali Campus", city="Kathmandu")
    log_in(client)
    old_hash = user.password

    response = client.patch(
        "/api/auth/me/",
        {
            "display_name": "Sita K",
            "college_id": college.pk,
            "password": "something-else-99",
            "email": "evil@example.com",
            "is_staff": True,
        },
    )

    assert response.status_code == 200
    user.refresh_from_db()
    assert (user.display_name, user.college) == ("Sita K", college)
    assert (user.email, user.is_staff, user.password) == ("sita@example.com", False, old_hash)
    assert client.get("/api/auth/me/").status_code == 200
    assert log_in(APIClient()).status_code == 200


def test_patch_can_clear_college(client, user):
    user.college = College.objects.create(name="Thapathali Campus", city="Kathmandu")
    user.save()
    client.force_authenticate(user)
    response = client.patch("/api/auth/me/", {"college_id": None}, format="json")
    assert response.data["college"] is None


def test_put_is_not_allowed(client, user):
    client.force_authenticate(user)
    assert client.put("/api/auth/me/", {"display_name": "X"}).status_code == 405


def test_password_change_keeps_this_session(client, user):
    log_in(client)
    other = APIClient()
    log_in(other)

    response = client.post(
        "/api/auth/password/",
        {"current_password": PASSWORD, "new_password": "sel-roti-9034"},
    )

    assert response.status_code == 204
    assert client.get("/api/auth/me/").status_code == 200
    assert other.get("/api/auth/me/").status_code == 403
    assert log_in(APIClient()).status_code == 400
    assert log_in(APIClient(), "sel-roti-9034").status_code == 200


@pytest.mark.parametrize(
    "body, field",
    [
        ({"current_password": "wrong", "new_password": "sel-roti-9034"}, "current_password"),
        ({"new_password": "sel-roti-9034"}, "current_password"),
        ({"current_password": PASSWORD, "new_password": "12345678"}, "new_password"),
        ({"current_password": PASSWORD, "new_password": "sita@example"}, "new_password"),
    ],
)
def test_password_change_rejected(client, user, body, field):
    client.force_authenticate(user)
    response = client.post("/api/auth/password/", body)
    assert response.status_code == 400
    assert field in response.data
    user.refresh_from_db()
    assert user.check_password(PASSWORD)
