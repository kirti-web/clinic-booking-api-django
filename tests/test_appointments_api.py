from datetime import timedelta

import pytest
from django.utils import timezone

from apps.appointments.models import Appointment, Status

from .helpers import at, future_monday, make_appointment

pytestmark = pytest.mark.django_db

URL = "/api/appointments"


@pytest.fixture
def schedule(patient, other_patient, doctor, other_doctor):
    day = future_monday()
    return {
        "mine": make_appointment(patient, doctor, at(day, 9)),
        "mine_elsewhere": make_appointment(patient, other_doctor, at(day + timedelta(days=1), 9)),
        "theirs": make_appointment(other_patient, doctor, at(day, 10), status=Status.CANCELLED),
        "unrelated": make_appointment(other_patient, other_doctor, at(day, 11)),
    }


def ids(response):
    return {row["id"] for row in response.data["results"]}


def test_anonymous_users_get_401(api_client, schedule):
    assert api_client.get(URL).status_code == 401
    response = api_client.post(URL, {}, format="json")
    assert response.status_code == 401
    assert response.data["code"] == "not_authenticated"


def test_patient_sees_only_own_appointments(client_for, patient, schedule):
    response = client_for(patient).get(URL)

    assert ids(response) == {schedule["mine"].id, schedule["mine_elsewhere"].id}


def test_doctor_sees_own_schedule(client_for, doctor, schedule):
    response = client_for(doctor.user).get(URL)

    assert ids(response) == {schedule["mine"].id, schedule["theirs"].id}


def test_doctor_filters_schedule_by_date_and_status(client_for, doctor, schedule):
    day = schedule["mine"].start.date()

    response = client_for(doctor.user).get(URL, {"date": day.isoformat(), "status": "booked"})

    assert ids(response) == {schedule["mine"].id}


def test_admin_sees_everything(client_for, admin_user, schedule):
    response = client_for(admin_user).get(URL)

    assert response.data["count"] == 4


def test_patient_cannot_open_someone_elses_appointment(client_for, other_patient, schedule):
    response = client_for(other_patient).get(f"{URL}/{schedule['mine'].id}")

    assert response.status_code == 404
    assert response.data["code"] == "not_found"


def test_patient_books_an_appointment(client_for, patient, doctor):
    start = at(future_monday(), 11, 30)

    response = client_for(patient).post(
        URL, {"doctor": doctor.id, "start": start.isoformat(), "reason": "Chest pain"}
    )

    assert response.status_code == 201
    assert response.data["status"] == "booked"
    assert response.data["doctor"]["name"] == "Dr. Sarah Mitchell"
    assert response.data["patient"]["id"] == patient.id


def test_booking_errors_use_the_standard_format(client_for, patient, other_patient, doctor):
    start = at(future_monday(), 9)
    make_appointment(other_patient, doctor, start)

    response = client_for(patient).post(URL, {"doctor": doctor.id, "start": start.isoformat()})

    assert response.status_code == 400
    assert response.data == {
        "code": "validation_error",
        "message": "Some of the submitted data is invalid.",
        "errors": {"start": ["This slot is already booked."]},
    }


def test_doctor_cannot_book(client_for, doctor, other_doctor):
    start = at(future_monday(), 9)

    response = client_for(doctor.user).post(URL, {"doctor": other_doctor.id, "start": start})

    assert response.status_code == 403


def test_patient_field_is_ignored_for_patients(client_for, patient, other_patient, doctor):
    start = at(future_monday(), 9)

    response = client_for(patient).post(
        URL, {"doctor": doctor.id, "start": start.isoformat(), "patient": other_patient.id}
    )

    assert response.status_code == 201
    assert Appointment.objects.get().patient == patient


def test_admin_books_on_behalf_of_a_patient(client_for, admin_user, patient, doctor):
    start = at(future_monday(), 9).isoformat()
    client = client_for(admin_user)

    missing = client.post(URL, {"doctor": doctor.id, "start": start})
    response = client.post(URL, {"doctor": doctor.id, "start": start, "patient": patient.id})

    assert missing.status_code == 400
    assert "patient" in missing.data["errors"]
    assert response.status_code == 201
    assert response.data["patient"]["id"] == patient.id


def test_patient_cancels_own_appointment(client_for, patient, schedule):
    response = client_for(patient).post(f"{URL}/{schedule['mine'].id}/cancel")

    assert response.status_code == 200
    assert response.data["status"] == "cancelled"


def test_doctor_marks_past_visit_completed(client_for, patient, doctor):
    past = make_appointment(patient, doctor, timezone.now() - timedelta(hours=2))

    response = client_for(doctor.user).post(f"{URL}/{past.id}/complete")

    assert response.status_code == 200
    assert response.data["status"] == "completed"


def test_doctor_cannot_cancel(client_for, doctor, schedule):
    response = client_for(doctor.user).post(f"{URL}/{schedule['mine'].id}/cancel")

    assert response.status_code == 403
    assert response.data["code"] == "permission_denied"
