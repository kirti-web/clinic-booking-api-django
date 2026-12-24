import itertools
import random
from datetime import time, timedelta
from decimal import Decimal
from typing import Any, NamedTuple

from django.core.management.base import BaseCommand, CommandParser
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Role, User
from apps.appointments.models import Appointment, Status
from apps.doctors.models import Doctor, Specialty, WorkingHours
from apps.doctors.slots import doctor_slots

DEMO_PASSWORD = "Password123!"

SPECIALTIES = {
    "General Practice": "Routine checkups, common illnesses and referrals.",
    "Cardiology": "Heart and blood vessel conditions.",
    "Dermatology": "Skin, hair and nail conditions.",
    "Pediatrics": "Care for infants, children and teenagers.",
    "Orthopedics": "Bones, joints and sports injuries.",
}

MORNING = (time(9), time(12))
AFTERNOON = (time(13), time(17))


class DemoDoctor(NamedTuple):
    first: str
    last: str
    specialty: str
    fee: int
    years: int
    weekdays: list[int]
    blocks: list[tuple[time, time]]
    slot_minutes: int


DOCTORS = [
    DemoDoctor("Sarah", "Mitchell", "Cardiology", 180, 14, [0, 1, 3], [MORNING, AFTERNOON], 30),
    DemoDoctor(
        "James", "Carter", "General Practice", 90, 8, [0, 1, 2, 3, 4], [MORNING, AFTERNOON], 20
    ),
    DemoDoctor("Priya", "Raman", "Pediatrics", 110, 11, [0, 2, 4], [MORNING, AFTERNOON], 30),
    DemoDoctor("Michael", "Brennan", "Orthopedics", 160, 19, [1, 3], [MORNING, AFTERNOON], 30),
    DemoDoctor("Laura", "Chen", "Dermatology", 140, 6, [0, 1, 2, 3], [MORNING], 30),
    DemoDoctor("David", "Okafor", "General Practice", 90, 4, [1, 2, 3, 4, 5], [AFTERNOON], 20),
    DemoDoctor("Emily", "Novak", "Dermatology", 150, 12, [2, 4], [MORNING, AFTERNOON], 45),
    DemoDoctor("Robert", "Alvarez", "Cardiology", 200, 22, [0, 2, 4], [MORNING], 60),
]

PATIENTS = [
    ("Olivia", "Bennett"),
    ("Noah", "Harris"),
    ("Emma", "Collins"),
    ("Liam", "Foster"),
    ("Ava", "Morgan"),
    ("Lucas", "Price"),
    ("Mia", "Turner"),
    ("Ethan", "Ward"),
    ("Grace", "Hughes"),
    ("Daniel", "Reed"),
]

REASONS = [
    "Annual checkup",
    "Follow-up visit",
    "Persistent cough",
    "Skin rash on forearm",
    "Knee pain after running",
    "Blood pressure review",
    "Vaccination",
    "",
]


class Command(BaseCommand):
    help = "Create demo specialties, doctors, patients and appointments. Safe to run repeatedly."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--reset-appointments",
            action="store_true",
            help="Delete all appointments before seeding.",
        )

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        if options["reset_appointments"]:
            Appointment.objects.all().delete()

        # Unique numbers in the fictional 555-0100 range so phone lookups match one person.
        self._phone_numbers = itertools.count(101)
        self._user("admin@example.com", "Alex", "Morgan", Role.ADMIN, is_staff=True)
        specialties = self._specialties()
        doctors = [self._doctor(row, specialties) for row in DOCTORS]
        patients = [
            self._user(f"{first.lower()}.{last.lower()}@example.com", first, last, Role.PATIENT)
            for first, last in PATIENTS
        ]
        created = self._appointments(doctors, patients)

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo data ready: {len(specialties)} specialties, {len(doctors)} doctors, "
                f"{len(patients)} patients, {created} new appointments."
            )
        )
        self.stdout.write(f"Log in with any demo account and the password {DEMO_PASSWORD}")

    def _user(self, email: str, first: str, last: str, role: Role, **extra: Any) -> User:
        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "first_name": first,
                "last_name": last,
                "role": role,
                "phone": f"+1 202 555 {next(self._phone_numbers):04d}",
                "is_superuser": role == Role.ADMIN,
                **extra,
            },
        )
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save(update_fields=["password"])
        return user

    def _specialties(self) -> dict[str, Specialty]:
        return {
            name: Specialty.objects.get_or_create(name=name, defaults={"description": text})[0]
            for name, text in SPECIALTIES.items()
        }

    def _doctor(self, row: DemoDoctor, specialties: dict[str, Specialty]) -> Doctor:
        user = self._user(f"dr.{row.last.lower()}@example.com", row.first, row.last, Role.DOCTOR)
        doctor, _ = Doctor.objects.update_or_create(
            user=user,
            defaults={
                "specialty": specialties[row.specialty],
                "consultation_fee": Decimal(row.fee),
                "years_experience": row.years,
                "bio": f"{row.specialty} doctor with {row.years} years of clinical experience.",
            },
        )
        for weekday in row.weekdays:
            for start, end in row.blocks:
                WorkingHours.objects.update_or_create(
                    doctor=doctor,
                    weekday=weekday,
                    start_time=start,
                    defaults={"end_time": end, "slot_minutes": row.slot_minutes},
                )
        return doctor

    def _appointments(self, doctors: list[Doctor], patients: list[User]) -> int:
        # A fixed seed per day keeps reruns on the same day from inventing new bookings.
        today = timezone.localdate()
        rng = random.Random(today.toordinal())
        now = timezone.now()
        created = 0

        for offset in range(-14, 15):
            day = today + timedelta(days=offset)
            for doctor in doctors:
                slots = doctor_slots(doctor, day)
                if not slots:
                    continue
                for slot in rng.sample(slots, k=min(len(slots), rng.randint(0, 3))):
                    patient = rng.choice(patients)
                    reason = rng.choice(REASONS)
                    status = self._status(rng.random(), past=slot.end <= now)

                    if Appointment.objects.filter(doctor=doctor, start=slot.start).exists():
                        continue
                    clash = Appointment.objects.active().filter(patient=patient)
                    if clash.overlapping(slot.start, slot.end).exists():
                        continue
                    Appointment.objects.create(
                        patient=patient,
                        doctor=doctor,
                        start=slot.start,
                        end=slot.end,
                        status=status,
                        reason=reason,
                    )
                    created += 1
        return created

    @staticmethod
    def _status(roll: float, *, past: bool) -> Status:
        # Leave a few past visits booked so doctors have outcomes to record.
        if past:
            if roll < 0.65:
                return Status.COMPLETED
            if roll < 0.75:
                return Status.NO_SHOW
            return Status.CANCELLED if roll < 0.9 else Status.BOOKED
        return Status.CANCELLED if roll < 0.15 else Status.BOOKED
