import pytest

from apps.accounts.models import Role, User

from .helpers import PASSWORD, make_user

pytestmark = pytest.mark.django_db

REGISTER_URL = "/api/auth/register"


def registration(**overrides):
    return {
        "email": "Grace.Hughes@Example.com",
        "password": "Correct-Horse-42",
        "first_name": "Grace",
        "last_name": "Hughes",
        "phone": "555-0142",
        **overrides,
    }


def test_register_creates_a_patient(api_client):
    response = api_client.post(REGISTER_URL, registration(role="admin"), format="json")

    assert response.status_code == 201
    user = User.objects.get(email="grace.hughes@example.com")
    assert user.role == Role.PATIENT
    assert user.check_password("Correct-Horse-42")
    assert "password" not in response.data


def test_register_rejects_duplicate_email_case_insensitively(api_client):
    make_user(email="grace.hughes@example.com")

    response = api_client.post(REGISTER_URL, registration(), format="json")

    assert response.status_code == 400
    assert response.data["code"] == "validation_error"
    assert "email" in response.data["errors"]


def test_register_rejects_weak_password(api_client):
    response = api_client.post(REGISTER_URL, registration(password="12345678"), format="json")

    assert response.status_code == 400
    assert "non_field_errors" in response.data["errors"]


def test_token_login_is_case_insensitive(api_client):
    make_user(email="olivia@example.com")

    response = api_client.post(
        "/api/auth/token", {"email": "Olivia@Example.com", "password": PASSWORD}, format="json"
    )

    assert response.status_code == 200
    assert {"access", "refresh"} <= response.data.keys()


def test_token_rejects_bad_password(api_client):
    make_user(email="olivia@example.com")

    response = api_client.post(
        "/api/auth/token", {"email": "olivia@example.com", "password": "nope"}, format="json"
    )

    assert response.status_code == 401
    assert response.data["code"] == "no_active_account"


def test_me_requires_authentication(api_client):
    response = api_client.get("/api/me")

    assert response.status_code == 401
    assert response.data == {
        "code": "not_authenticated",
        "message": "Authentication credentials were not provided.",
    }


def test_me_returns_and_updates_profile(client_for, patient):
    client = client_for(patient)

    assert client.get("/api/me").data["email"] == patient.email

    response = client.patch("/api/me", {"phone": "555-0199", "role": "admin"}, format="json")

    assert response.status_code == 200
    patient.refresh_from_db()
    assert patient.phone == "555-0199"
    assert patient.role == Role.PATIENT
