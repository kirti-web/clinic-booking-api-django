from collections.abc import Callable

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import Role, User
from apps.doctors.models import Doctor

from .helpers import make_doctor, make_user


@pytest.fixture(autouse=True)
def _fast_password_hashing(settings):
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def client_for() -> Callable[[User], APIClient]:
    def build(user: User) -> APIClient:
        client = APIClient()
        client.force_authenticate(user)
        return client

    return build


@pytest.fixture
def patient(db) -> User:
    return make_user(Role.PATIENT, first_name="Olivia", last_name="Bennett")


@pytest.fixture
def other_patient(db) -> User:
    return make_user(Role.PATIENT, first_name="Noah", last_name="Harris")


@pytest.fixture
def admin_user(db) -> User:
    return make_user(Role.ADMIN, first_name="Alex", last_name="Morgan")


@pytest.fixture
def doctor(db) -> Doctor:
    return make_doctor(first_name="Sarah", last_name="Mitchell", specialty="Cardiology")


@pytest.fixture
def other_doctor(db) -> Doctor:
    return make_doctor(first_name="James", last_name="Carter")
