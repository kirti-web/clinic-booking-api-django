from typing import Any

import pytest
from django.urls import reverse
from rest_framework.response import Response
from rest_framework.test import APIClient

from apps.appointments.models import Appointment, Status
from apps.voice_agent.speech import same_phone, spoken_list, spoken_time

from .helpers import at, future_monday, make_appointment, make_user

pytestmark = pytest.mark.django_db

KEY = "local-voice-agent-key"
CALLER_NUMBER = "+12025550110"


def call(
    name: str, args: dict[str, Any], key: str | None = KEY, from_number: str = CALLER_NUMBER
) -> Response:
    body = {"call": {"from_number": from_number}, "args": args}
    headers = {"X-Agent-Key": key} if key else {}
    response: Response = APIClient().post(reverse(name), body, format="json", headers=headers)
    return response


@pytest.fixture
def caller(patient):
    patient.phone = "+1 202 555 0110"
    patient.save(update_fields=["phone"])
    return patient


@pytest.mark.parametrize("key", [None, "wrong-key"])
def test_requires_the_agent_key(doctor, key):
    response = call("agent-find-doctors", {"specialty": "cardio"}, key=key)

    assert response.status_code == 403


def test_find_doctors_by_specialty(doctor, other_doctor):
    response = call("agent-find-doctors", {"specialty": "cardio"})

    assert response.status_code == 200
    assert response.data["success"] is True
    assert response.data["message"] == "I found Dr. Sarah Mitchell, Cardiology."
    assert [item["id"] for item in response.data["doctors"]] == [doctor.pk]


def test_accepts_a_plain_body(doctor):
    response = APIClient().post(
        reverse("agent-find-doctors"), {"name": "mitchell"}, headers={"X-Agent-Key": KEY}
    )

    assert response.data["doctors"][0]["id"] == doctor.pk


def test_available_slots_are_spoken(doctor):
    monday = future_monday()
    make_appointment(make_user(), doctor, at(monday, 9))

    response = call("agent-slots", {"doctor_id": doctor.pk, "date": monday.isoformat()})

    assert response.data["success"] is True
    assert len(response.data["slots"]) == 5
    assert "is free on" in response.data["message"]
    assert response.data["message"].endswith("at 9:30 AM, 10 AM, 10:30 AM, 11 AM and 11:30 AM.")


def test_find_patient_by_caller_id(caller, doctor):
    visit = make_appointment(caller, doctor, at(future_monday(), 10))

    response = call("agent-find-patient", {})

    assert response.data["success"] is True
    assert [item["id"] for item in response.data["upcoming_appointments"]] == [visit.pk]
    assert response.data["message"].startswith("This is Olivia Bennett. Upcoming appointments:")


def test_find_patient_ignores_staff_and_unknown_numbers(caller, doctor):
    doctor.user.phone = "+1 202 555 0199"
    doctor.user.save(update_fields=["phone"])

    for number in ("+12025550199", "+12025550177"):
        response = call("agent-find-patient", {}, from_number=number)
        assert response.data["success"] is False


def test_book_appointment(caller, doctor):
    start = at(future_monday(), 10, 30)

    response = call(
        "agent-book",
        {"doctor_id": doctor.pk, "start": start.isoformat()},
    )

    assert response.data["success"] is True
    assert response.data["message"].startswith("You are booked with Dr. Sarah Mitchell on Monday")
    appointment = Appointment.objects.get(pk=response.data["appointment_id"])
    assert (appointment.patient, appointment.start) == (caller, start)


def test_booking_rules_come_back_as_a_message(caller, other_patient, doctor):
    start = at(future_monday(), 10)
    make_appointment(other_patient, doctor, start)

    response = call(
        "agent-book",
        {"doctor_id": doctor.pk, "start": start.isoformat()},
    )

    assert response.status_code == 200
    assert response.data == {"success": False, "message": "This slot is already booked."}


def test_patient_id_from_the_model_is_ignored(caller, other_patient, doctor):
    start = at(future_monday(), 10, 30)

    call("agent-book", {"patient_id": other_patient.pk, "doctor_id": doctor.pk, "start": start})

    assert Appointment.objects.get().patient == caller


def test_caller_number_is_required(caller, doctor):
    response = APIClient().post(
        reverse("agent-find-patient"), {"phone": CALLER_NUMBER}, headers={"X-Agent-Key": KEY}
    )

    assert response.status_code == 400
    assert "call" in response.data["errors"]


def test_invalid_input_is_a_400(doctor):
    response = call("agent-slots", {"date": "next monday"})

    assert response.status_code == 400
    assert set(response.data["errors"]) == {"doctor_id", "date"}


def test_cancel_appointment(caller, doctor):
    visit = make_appointment(caller, doctor, at(future_monday(), 11))

    response = call("agent-cancel", {"appointment_id": visit.pk})

    assert response.data["success"] is True
    visit.refresh_from_db()
    assert visit.status == Status.CANCELLED


def test_cannot_cancel_someone_elses_appointment(caller, other_patient, doctor):
    visit = make_appointment(other_patient, doctor, at(future_monday(), 11))

    response = call("agent-cancel", {"appointment_id": visit.pk})

    assert response.data["success"] is False
    visit.refresh_from_db()
    assert visit.status == Status.BOOKED


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ("+1 202 555 0110", "2025550110", True),
        ("+1 202 555 0110", "555 0110", False),
    ],
)
def test_same_phone(a, b, expected):
    assert same_phone(a, b) is expected


def test_spoken_helpers():
    assert spoken_list(["A", "B", "C"]) == "A, B and C"
    assert spoken_time(at(future_monday(), 13, 5)) == "1:05 PM"
