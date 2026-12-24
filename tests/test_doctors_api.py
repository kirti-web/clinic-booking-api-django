import pytest

from .helpers import at, future_monday, make_appointment

pytestmark = pytest.mark.django_db


def test_doctor_list_is_public_and_paginated(api_client, doctor, other_doctor):
    response = api_client.get("/api/doctors")

    assert response.status_code == 200
    assert response.data["count"] == 2
    names = [row["name"] for row in response.data["results"]]
    assert names == ["Dr. James Carter", "Dr. Sarah Mitchell"]


def test_doctor_list_filters_by_specialty(api_client, doctor, other_doctor):
    response = api_client.get("/api/doctors", {"specialty": doctor.specialty_id})

    assert [row["id"] for row in response.data["results"]] == [doctor.id]


def test_doctor_list_searches_by_name(api_client, doctor, other_doctor):
    response = api_client.get("/api/doctors", {"search": "mitch"})

    assert [row["id"] for row in response.data["results"]] == [doctor.id]


def test_doctor_list_hides_inactive_doctors(api_client, doctor, other_doctor):
    doctor.is_active = False
    doctor.save()

    response = api_client.get("/api/doctors")

    assert [row["id"] for row in response.data["results"]] == [other_doctor.id]


def test_doctor_detail_includes_working_hours(api_client, doctor):
    response = api_client.get(f"/api/doctors/{doctor.id}")

    assert response.status_code == 200
    assert response.data["specialty"]["name"] == "Cardiology"
    assert len(response.data["working_hours"]) == 5
    assert response.data["working_hours"][0]["weekday_name"] == "Monday"


def test_slots_endpoint_lists_free_slots(api_client, doctor, patient):
    day = future_monday()
    make_appointment(patient, doctor, at(day, 9))

    response = api_client.get(f"/api/doctors/{doctor.id}/slots", {"date": day.isoformat()})

    assert response.status_code == 200
    assert len(response.data) == 5
    assert response.data[0]["start"] == at(day, 9, 30).isoformat().replace("+00:00", "Z")


def test_slots_endpoint_requires_valid_date(api_client, doctor):
    response = api_client.get(f"/api/doctors/{doctor.id}/slots", {"date": "next-monday"})

    assert response.status_code == 400
    assert "date" in response.data["errors"]


def test_specialties_are_public(api_client, doctor, other_doctor):
    response = api_client.get("/api/specialties")

    assert [row["name"] for row in response.data] == ["Cardiology", "General Practice"]
