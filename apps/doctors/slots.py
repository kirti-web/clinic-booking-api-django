from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo

from django.utils import timezone

from apps.appointments.models import Appointment

from .models import Doctor, WorkingHours


# A bookable time window. Slots are worked out from working hours, never stored.
@dataclass(frozen=True)
class Slot:
    start: datetime
    end: datetime

    def overlaps(self, start: datetime, end: datetime) -> bool:
        return self.start < end and start < self.end


def build_slots(hours: Iterable[WorkingHours], day: date, tz: tzinfo) -> list[Slot]:
    slots = []
    for block in hours:
        if block.weekday != day.weekday():
            continue
        step = timedelta(minutes=block.slot_minutes)
        start = datetime.combine(day, block.start_time, tzinfo=tz)
        block_end = datetime.combine(day, block.end_time, tzinfo=tz)
        # A trailing remainder shorter than one slot is not bookable.
        while start + step <= block_end:
            slots.append(Slot(start=start, end=start + step))
            start += step
    return sorted(slots, key=lambda slot: slot.start)


# Working hours are clinic local time, so slots are built in the clinic's timezone.
def doctor_slots(doctor: Doctor, day: date) -> list[Slot]:
    return build_slots(doctor.working_hours.all(), day, timezone.get_current_timezone())


def available_slots(doctor: Doctor, day: date, *, now: datetime | None = None) -> list[Slot]:
    now = now or timezone.now()
    slots = doctor_slots(doctor, day)
    if not slots:
        return []
    # One query for the whole day's bookings, then a check per slot in memory.
    booked = list(
        Appointment.objects.active()
        .filter(doctor=doctor)
        .overlapping(slots[0].start, slots[-1].end)
        .values_list("start", "end")
    )
    return [
        slot
        for slot in slots
        if slot.start > now and not any(slot.overlaps(start, end) for start, end in booked)
    ]


# Used when booking, to confirm the requested start is a real slot.
def find_slot(doctor: Doctor, start: datetime) -> Slot | None:
    day = timezone.localtime(start).date()
    return next((slot for slot in doctor_slots(doctor, day) if slot.start == start), None)
