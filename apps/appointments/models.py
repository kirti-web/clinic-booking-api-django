from datetime import datetime
from typing import TYPE_CHECKING

from django.conf import settings
from django.db import models

from apps.accounts.models import Role
from apps.doctors.models import Doctor

if TYPE_CHECKING:
    from apps.accounts.models import User


class Status(models.TextChoices):
    BOOKED = "booked", "Booked"
    CANCELLED = "cancelled", "Cancelled"
    COMPLETED = "completed", "Completed"
    NO_SHOW = "no_show", "No show"


# Every status except cancelled keeps the slot occupied.
ACTIVE_STATUSES = [Status.BOOKED, Status.COMPLETED, Status.NO_SHOW]


class AppointmentQuerySet(models.QuerySet["Appointment"]):
    def active(self) -> "AppointmentQuerySet":
        return self.filter(status__in=ACTIVE_STATUSES)

    def overlapping(self, start: datetime, end: datetime) -> "AppointmentQuerySet":
        return self.filter(start__lt=end, end__gt=start)

    # The one place that decides who can see which appointments.
    def visible_to(self, user: "User") -> "AppointmentQuerySet":
        if user.is_admin:
            return self.all()
        if user.is_doctor:
            return self.filter(doctor__user=user)
        if user.is_patient:
            return self.filter(patient=user)
        return self.none()


class Appointment(models.Model):
    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="appointments",
        limit_choices_to={"role": Role.PATIENT},
    )
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name="appointments")
    start = models.DateTimeField()
    end = models.DateTimeField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.BOOKED)
    reason = models.TextField(blank=True, max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = AppointmentQuerySet.as_manager()

    class Meta:
        ordering = ["start"]
        indexes = [
            models.Index(fields=["doctor", "start"]),
            models.Index(fields=["patient", "start"]),
        ]
        constraints = [
            # The database itself refuses a second active booking for the same doctor and time.
            models.UniqueConstraint(
                fields=["doctor", "start"],
                condition=models.Q(status__in=ACTIVE_STATUSES),
                name="unique_active_doctor_slot",
                violation_error_message="This slot is already booked.",
            ),
            models.CheckConstraint(
                condition=models.Q(end__gt=models.F("start")),
                name="appointment_end_after_start",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.doctor} with {self.patient} at {self.start:%Y-%m-%d %H:%M}"
