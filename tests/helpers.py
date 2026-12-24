import itertools
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from django.utils import timezone

from apps.accounts.models import Role, User
from apps.appointments.models import Appointment, Status
from apps.doctors.models import Doctor, Specialty, WorkingHours

PASSWORD = "Clinic-Pass-2024"

_sequence = itertools.count(1)


def make_user(role: Role = Role.PATIENT, **extra: Any) -> User:
    n = next(_sequence)
    extra.setdefault("email", f"user{n}@example.com")
    extra.setdefault("first_name", "Test")
    extra.setdefault("last_name", f"User{n}")
    return User.objects.create_user(password=PASSWORD, role=role, **extra)


def make_doctor(
    *,
    specialty: str = "General Practice",
    weekdays: Iterable[int] = range(5),
    hours: tuple[time, time] = (time(9), time(12)),
    slot_minutes: int = 30,
    **user_extra: Any,
) -> Doctor:
    doctor = Doctor.objects.create(
        user=make_user(Role.DOCTOR, **user_extra),
        specialty=Specialty.objects.get_or_create(name=specialty)[0],
        consultation_fee=Decimal("100.00"),
        years_experience=5,
    )
    for weekday in weekdays:
        WorkingHours.objects.create(
            doctor=doctor,
            weekday=weekday,
            start_time=hours[0],
            end_time=hours[1],
            slot_minutes=slot_minutes,
        )
    return doctor


def make_appointment(
    patient: User,
    doctor: Doctor,
    start: datetime,
    status: Status = Status.BOOKED,
    minutes: int = 30,
) -> Appointment:
    return Appointment.objects.create(
        patient=patient,
        doctor=doctor,
        start=start,
        end=start + timedelta(minutes=minutes),
        status=status,
    )


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=timezone.get_current_timezone())


# 8 to 14 days ahead, well clear of the cancellation notice window.
def future_monday() -> date:
    today = timezone.localdate()
    return today + timedelta(days=7 - today.weekday() + 7)
