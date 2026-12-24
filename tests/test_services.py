from datetime import timedelta

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError

from apps.appointments.models import Appointment, Status
from apps.appointments.services import book_appointment, cancel_appointment, record_outcome

from .helpers import at, future_monday, make_appointment

pytestmark = pytest.mark.django_db


def errors(exc: pytest.ExceptionInfo[ValidationError]) -> list[str]:
    return exc.value.message_dict["start"]


def test_books_a_free_slot(patient, doctor):
    start = at(future_monday(), 9, 30)

    appointment = book_appointment(patient=patient, doctor=doctor, start=start, reason="Checkup")

    assert appointment.status == Status.BOOKED
    assert appointment.end == start + timedelta(minutes=30)
    assert appointment.reason == "Checkup"


def test_rejects_past_time(patient, doctor):
    start = at(future_monday(), 9)

    with pytest.raises(ValidationError) as exc:
        book_appointment(
            patient=patient, doctor=doctor, start=start, now=start + timedelta(hours=1)
        )

    assert errors(exc) == ["Choose a time in the future."]


@pytest.mark.parametrize(
    ("hour", "minute"),
    [(9, 10), (8, 30)],
    ids=["misaligned", "before-hours"],
)
def test_rejects_times_that_are_not_slots(patient, doctor, hour, minute):
    with pytest.raises(ValidationError) as exc:
        book_appointment(patient=patient, doctor=doctor, start=at(future_monday(), hour, minute))

    assert "not one of the doctor's appointment slots" in errors(exc)[0]


def test_rejects_double_booking(patient, other_patient, doctor):
    start = at(future_monday(), 10)
    book_appointment(patient=other_patient, doctor=doctor, start=start)

    with pytest.raises(ValidationError) as exc:
        book_appointment(patient=patient, doctor=doctor, start=start)

    assert errors(exc) == ["This slot is already booked."]


def test_cancelled_slot_can_be_rebooked(patient, other_patient, doctor):
    start = at(future_monday(), 10)
    make_appointment(other_patient, doctor, start, status=Status.CANCELLED)

    appointment = book_appointment(patient=patient, doctor=doctor, start=start)

    assert appointment.patient == patient


def test_database_blocks_double_booking(patient, other_patient, doctor):
    start = at(future_monday(), 11)
    make_appointment(patient, doctor, start)

    with pytest.raises(IntegrityError):
        make_appointment(other_patient, doctor, start)


def test_patient_cannot_hold_overlapping_appointments(patient, doctor, other_doctor):
    start = at(future_monday(), 10)
    book_appointment(patient=patient, doctor=other_doctor, start=start)

    with pytest.raises(ValidationError) as exc:
        book_appointment(patient=patient, doctor=doctor, start=start)

    assert errors(exc) == ["You already have another appointment at this time."]
    assert Appointment.objects.filter(patient=patient).count() == 1


def test_only_patients_can_be_booked(doctor, other_doctor):
    with pytest.raises(ValidationError) as exc:
        book_appointment(patient=other_doctor.user, doctor=doctor, start=at(future_monday(), 9))

    assert "patient" in exc.value.message_dict


def test_inactive_doctor_cannot_be_booked(patient, doctor):
    doctor.is_active = False
    doctor.save()

    with pytest.raises(ValidationError) as exc:
        book_appointment(patient=patient, doctor=doctor, start=at(future_monday(), 9))

    assert "doctor" in exc.value.message_dict


@pytest.fixture
def appointment(patient, doctor):
    return make_appointment(patient, doctor, at(future_monday(), 10))


def test_patient_can_cancel_well_in_advance(appointment, patient):
    now = appointment.start - timedelta(hours=25)

    cancel_appointment(appointment, by=patient, now=now)

    appointment.refresh_from_db()
    assert appointment.status == Status.CANCELLED


def test_patient_cannot_cancel_inside_notice_window(appointment, patient):
    now = appointment.start - timedelta(hours=23)

    with pytest.raises(ValidationError, match="24 hours"):
        cancel_appointment(appointment, by=patient, now=now)

    appointment.refresh_from_db()
    assert appointment.status == Status.BOOKED


def test_admin_can_cancel_at_short_notice(appointment, admin_user):
    cancel_appointment(appointment, by=admin_user, now=appointment.start - timedelta(minutes=5))

    assert appointment.status == Status.CANCELLED


def test_patient_cannot_cancel_someone_elses_appointment(appointment, other_patient):
    with pytest.raises(PermissionDenied):
        cancel_appointment(appointment, by=other_patient)


def test_only_booked_appointments_can_be_cancelled(appointment, patient):
    appointment.status = Status.COMPLETED
    appointment.save()

    with pytest.raises(ValidationError, match="Only booked"):
        cancel_appointment(appointment, by=patient)


def test_doctor_cannot_record_outcome_before_start(appointment, doctor):
    with pytest.raises(ValidationError, match="has started"):
        record_outcome(
            appointment,
            by=doctor.user,
            status=Status.COMPLETED,
            now=appointment.start - timedelta(minutes=1),
        )


def test_doctor_records_outcome_after_start(appointment, doctor):
    later = appointment.start + timedelta(minutes=5)

    record_outcome(appointment, by=doctor.user, status=Status.NO_SHOW, now=later)

    appointment.refresh_from_db()
    assert appointment.status == Status.NO_SHOW


def test_doctor_cannot_update_another_doctors_appointment(appointment, other_doctor):
    with pytest.raises(PermissionDenied):
        record_outcome(
            appointment,
            by=other_doctor.user,
            status=Status.COMPLETED,
            now=appointment.start + timedelta(hours=1),
        )
