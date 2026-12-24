import pytest

from .helpers import future_monday

pytestmark = pytest.mark.django_db


def test_patient_journey_from_signup_to_cancellation(api_client, doctor):
    signup = {
        "email": "mia.turner@example.com",
        "password": "Blue-Harbor-73",
        "first_name": "Mia",
        "last_name": "Turner",
    }
    assert api_client.post("/api/auth/register", signup, format="json").status_code == 201

    tokens = api_client.post(
        "/api/auth/token",
        {"email": signup["email"], "password": signup["password"]},
        format="json",
    ).data
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    doctors = api_client.get("/api/doctors", {"search": "Mitchell"}).data["results"]
    assert [row["id"] for row in doctors] == [doctor.id]

    day = future_monday().isoformat()
    slots = api_client.get(f"/api/doctors/{doctor.id}/slots", {"date": day}).data
    assert len(slots) == 6

    booking = api_client.post(
        "/api/appointments",
        {"doctor": doctor.id, "start": slots[2]["start"], "reason": "Follow-up visit"},
        format="json",
    )
    assert booking.status_code == 201

    slots_after = api_client.get(f"/api/doctors/{doctor.id}/slots", {"date": day}).data
    assert slots[2] not in slots_after

    mine = api_client.get("/api/appointments").data
    assert [row["id"] for row in mine["results"]] == [booking.data["id"]]

    cancelled = api_client.post(f"/api/appointments/{booking.data['id']}/cancel")
    assert cancelled.data["status"] == "cancelled"

    slots_final = api_client.get(f"/api/doctors/{doctor.id}/slots", {"date": day}).data
    assert slots_final == slots
