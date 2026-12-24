import pytest
from django.core.management import call_command

from apps.accounts.models import Role, User
from apps.appointments.models import Appointment
from apps.doctors.models import Doctor, Specialty, WorkingHours

pytestmark = pytest.mark.django_db


def test_health(api_client):
    response = api_client.get("/api/health")

    assert response.status_code == 200
    assert response.data == {"status": "ok", "database": "ok"}


def test_schema_and_docs_render(client):
    assert client.get("/api/schema").status_code == 200
    assert client.get("/docs").status_code == 200


def counts():
    return (
        User.objects.count(),
        Specialty.objects.count(),
        Doctor.objects.count(),
        WorkingHours.objects.count(),
        Appointment.objects.count(),
    )


def test_seed_demo_is_idempotent():
    call_command("seed_demo", verbosity=0)
    first = counts()
    call_command("seed_demo", verbosity=0)

    assert counts() == first
    assert first[:3] == (19, 5, 8)
    assert first[4] > 0
    admin = User.objects.get(email="admin@example.com")
    assert admin.role == Role.ADMIN
    assert admin.check_password("Password123!")
