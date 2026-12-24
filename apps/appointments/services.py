from datetime import datetime, timedelta

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.doctors.models import Doctor
from apps.doctors.slots import find_slot

from .models import Appointment, Status

SLOT_TAKEN = "This slot is already booked."


# All booking rules live here, so the REST API and the voice agent behave the same way.
# `now` can be passed in so tests don't depend on the real clock.
def book_appointment(
    *,
    patient: User,
    doctor: Doctor,
    start: datetime,
    reason: str = "",
    now: datetime | None = None,
) -> Appointment:
    now = now or timezone.now()
    if not patient.is_patient:
        raise ValidationError({"patient": "Appointments can only be booked for patients."})
    if not doctor.is_active:
        raise ValidationError({"doctor": "This doctor is not taking appointments."})
    if start <= now:
        raise ValidationError({"start": "Choose a time in the future."})

    # The requested time has to line up exactly with one of the doctor's slots.
    slot = find_slot(doctor, start)
    if slot is None:
        raise ValidationError({"start": "This time is not one of the doctor's appointment slots."})

    # The doctor has to be free, and the patient can't be booked somewhere else at that time.
    active = Appointment.objects.active().overlapping(slot.start, slot.end)
    if active.filter(doctor=doctor).exists():
        raise ValidationError({"start": SLOT_TAKEN})
    if active.filter(patient=patient).exists():
        raise ValidationError({"start": "You already have another appointment at this time."})

    try:
        with transaction.atomic():
            return Appointment.objects.create(
                patient=patient, doctor=doctor, start=slot.start, end=slot.end, reason=reason
            )
    except IntegrityError as exc:
        # Lost a race with a concurrent booking; the unique constraint caught it.
        raise ValidationError({"start": SLOT_TAKEN}) from exc


def cancel_appointment(
    appointment: Appointment, *, by: User, now: datetime | None = None
) -> Appointment:
    now = now or timezone.now()
    if appointment.status != Status.BOOKED:
        raise ValidationError("Only booked appointments can be cancelled.")

    # Admins can cancel any time. Patients only their own, and only outside the notice window.
    if not by.is_admin:
        if appointment.patient_id != by.pk:
            raise PermissionDenied("You can only cancel your own appointments.")
        hours = settings.CLINIC_CANCELLATION_NOTICE_HOURS
        if appointment.start - now < timedelta(hours=hours):
            raise ValidationError(
                f"Appointments can be cancelled online up to {hours} hours before the start time. "
                "Please call the clinic."
            )

    appointment.status = Status.CANCELLED
    appointment.save(update_fields=["status", "updated_at"])
    return appointment


# The visit's doctor records the outcome once it has started. Admins can do it any time.
def record_outcome(
    appointment: Appointment, *, by: User, status: Status, now: datetime | None = None
) -> Appointment:
    if status not in (Status.COMPLETED, Status.NO_SHOW):
        raise ValueError(f"{status} is not an outcome status")
    now = now or timezone.now()
    if appointment.status != Status.BOOKED:
        raise ValidationError("Only booked appointments can be marked as completed or no-show.")

    if not by.is_admin:
        if appointment.doctor.user_id != by.pk:
            raise PermissionDenied("You can only update your own appointments.")
        if appointment.start > now:
            raise ValidationError("You can record the outcome once the appointment has started.")

    appointment.status = status
    appointment.save(update_fields=["status", "updated_at"])
    return appointment
