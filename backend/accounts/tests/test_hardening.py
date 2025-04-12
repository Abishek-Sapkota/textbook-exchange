import pytest
from rest_framework.test import APIClient

from accounts.models import User

pytestmark = pytest.mark.django_db


def test_password_change_is_throttled():
    client = APIClient()
    client.force_login(User.objects.create_user("t@example.com", "x", display_name="T"))
    data = {"current_password": "wrong", "new_password": "a-Long-enough-pass-1"}
    codes = [client.post("/api/auth/password/", data).status_code for _ in range(11)]
    assert codes == [400] * 10 + [429]


def test_faked_forwarded_header_does_not_bypass_login_throttle():
    client = APIClient()
    data = {"email": "nobody@example.com", "password": "wrong"}
    codes = [
        client.post("/api/auth/login/", data, HTTP_X_FORWARDED_FOR=f"10.0.0.{n}").status_code
        for n in range(11)
    ]
    assert codes == [400] * 10 + [429]


def test_password_cannot_resemble_display_name():
    data = {
        "email": "someone@example.com",
        "password": "bishnumaya1",
        "display_name": "Bishnumaya",
    }
    response = APIClient().post("/api/auth/register/", data)
    assert response.status_code == 400
    assert "password" in response.json()
