from datetime import UTC, date, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from apps.appointments.models import Status
from apps.doctors.models import WorkingHours
from apps.doctors.slots import available_slots, build_slots

from .helpers import at, future_monday, make_appointment

MONDAY = date(2030, 1, 7)


def block(weekday: int, start: time, end: time, minutes: int = 30) -> WorkingHours:
    return WorkingHours(weekday=weekday, start_time=start, end_time=end, slot_minutes=minutes)


def test_build_slots_splits_working_hours():
    slots = build_slots([block(0, time(9), time(11))], MONDAY, UTC)

    assert [slot.start.time() for slot in slots] == [time(9), time(9, 30), time(10), time(10, 30)]
    assert slots[-1].end.time() == time(11)


def test_build_slots_merges_blocks_in_order():
    hours = [block(0, time(14), time(15)), block(0, time(9), time(10), minutes=20)]

    slots = build_slots(hours, MONDAY, UTC)

    assert [slot.start.strftime("%H:%M") for slot in slots] == [
        "09:00",
        "09:20",
        "09:40",
        "14:00",
        "14:30",
    ]


def test_build_slots_uses_clinic_timezone():
    tz = ZoneInfo("America/New_York")

    slots = build_slots([block(0, time(9), time(10))], MONDAY, tz)

    assert slots[0].start.astimezone(UTC).hour == 14


@pytest.mark.django_db
def test_available_slots_excludes_booked_times(doctor, patient):
    day = future_monday()
    make_appointment(patient, doctor, at(day, 9, 30))

    starts = [slot.start for slot in available_slots(doctor, day)]

    assert at(day, 9, 30) not in starts
    assert len(starts) == 5


@pytest.mark.django_db
def test_cancelled_appointment_frees_the_slot(doctor, patient):
    day = future_monday()
    make_appointment(patient, doctor, at(day, 9, 30), status=Status.CANCELLED)

    starts = [slot.start for slot in available_slots(doctor, day)]

    assert at(day, 9, 30) in starts


@pytest.mark.django_db
def test_available_slots_excludes_past_times(doctor):
    day = future_monday()
    now = at(day, 10, 15)

    starts = [slot.start for slot in available_slots(doctor, day, now=now)]

    assert starts == [at(day, 10, 30), at(day, 11), at(day, 11, 30)]


@pytest.mark.django_db
def test_available_slots_empty_on_day_off(doctor):
    saturday = future_monday() + timedelta(days=5)

    assert available_slots(doctor, saturday) == []
