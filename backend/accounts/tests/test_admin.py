import pytest

from accounts.models import User

from .conftest import PASSWORD

pytestmark = pytest.mark.django_db


def test_admin_can_add_and_edit_users(admin_client):
    assert admin_client.get("/admin/accounts/user/add/").status_code == 200
    response = admin_client.post(
        "/admin/accounts/user/add/",
        {
            "email": "hari@example.com",
            "display_name": "Hari",
            "usable_password": "true",
            "password1": PASSWORD,
            "password2": PASSWORD,
        },
    )
    assert response.status_code == 302
    user = User.objects.get(email="hari@example.com")
    assert user.password != PASSWORD
    assert user.check_password(PASSWORD)
    assert admin_client.get(f"/admin/accounts/user/{user.pk}/change/").status_code == 200
    assert admin_client.get(f"/admin/accounts/user/{user.pk}/password/").status_code == 200
    assert admin_client.get("/admin/accounts/user/?q=hari").status_code == 200
