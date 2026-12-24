from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    extend_schema,
    extend_schema_view,
    inline_serializer,
)
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role, User
from apps.appointments.models import Appointment, Status
from apps.appointments.services import book_appointment, cancel_appointment
from apps.doctors.models import Doctor
from apps.doctors.slots import available_slots

from .auth import AGENT_KEY_HEADER, HasAgentKey
from .serializers import (
    AvailableSlotsInput,
    BookAppointmentInput,
    CallInput,
    CancelAppointmentInput,
    FindDoctorsInput,
    FindPatientInput,
)
from .speech import same_phone, spoken_datetime, spoken_day, spoken_list, spoken_time

# More than six times read out in a row is hard to follow on a call.
MAX_SPOKEN_SLOTS = 6

Result = dict[str, Any]


def failed(message: str) -> Result:
    return {"success": False, "message": message}


# Finds the patient record for the number the call came from.
def caller_patient(body: dict[str, Any]) -> User | None:
    call = body.get("call")
    serializer = CallInput(data=call if isinstance(call, dict) else {})
    if not serializer.is_valid():
        raise serializers.ValidationError({"call": serializer.errors})
    phone = serializer.validated_data["from_number"]
    patients = User.objects.filter(role=Role.PATIENT, is_active=True).exclude(phone="")
    return next((user for user in patients if same_phone(user.phone, phone)), None)


class AgentToolView(APIView):
    authentication_classes = []
    permission_classes = [HasAgentKey]
    input_serializer: type[serializers.Serializer[Any]]
    needs_caller = False
    run: Callable[..., Result]

    def post(self, request: Request) -> Response:
        body = request.data if isinstance(request.data, dict) else {}
        # Retell sends the model's arguments under "args" and the call details under "call".
        args = body["args"] if isinstance(body.get("args"), dict) else body
        serializer = self.input_serializer(data=args)
        serializer.is_valid(raise_exception=True)
        params = dict(serializer.validated_data)
        if self.needs_caller:
            # Who is calling comes from the call details, never from what the model passes in.
            patient = caller_patient(body)
            if patient is None:
                return Response(failed("No patient record matches this phone number."))
            params["patient"] = patient
        try:
            return Response(self.run(**params))
        except (ValidationError, PermissionDenied) as exc:
            # The agent reads the message out, so rule violations are answers, not errors.
            message = exc.messages[0] if isinstance(exc, ValidationError) else str(exc)
            return Response(failed(message))


def tool_schema(summary: str) -> Callable[[type[AgentToolView]], type[AgentToolView]]:
    def decorate(view: type[AgentToolView]) -> type[AgentToolView]:
        fields: dict[str, serializers.Field[Any, Any, Any, Any]] = {
            "args": view.input_serializer(required=False)
        }
        if view.needs_caller:
            fields["call"] = CallInput()
        request = inline_serializer(view.__name__.removesuffix("View") + "Request", fields)
        schema = extend_schema(
            tags=["voice agent"],
            summary=summary,
            request=request,
            responses=OpenApiTypes.OBJECT,
            parameters=[OpenApiParameter(AGENT_KEY_HEADER, location="header", required=True)],
        )
        decorated: type[AgentToolView] = extend_schema_view(post=schema)(view)
        return decorated

    return decorate


def active_doctor(doctor_id: int) -> Doctor | None:
    return (
        Doctor.objects.select_related("user", "specialty")
        .filter(pk=doctor_id, is_active=True)
        .first()
    )


@tool_schema("Find doctors by specialty or name")
class FindDoctorsView(AgentToolView):
    input_serializer = FindDoctorsInput

    def run(self, specialty: str = "", name: str = "") -> Result:
        doctors = Doctor.objects.filter(is_active=True).select_related("user", "specialty")
        if specialty:
            doctors = doctors.filter(specialty__name__icontains=specialty)
        if name:
            doctors = doctors.filter(
                Q(user__first_name__icontains=name) | Q(user__last_name__icontains=name)
            )
        found = list(doctors[:5])
        if not found:
            return failed("I could not find a doctor matching that.")
        names = spoken_list([f"{doctor.display_name}, {doctor.specialty.name}" for doctor in found])
        return {
            "success": True,
            "message": f"I found {names}.",
            "doctors": [
                {
                    "id": doctor.pk,
                    "name": doctor.display_name,
                    "specialty": doctor.specialty.name,
                    "consultation_fee": str(doctor.consultation_fee),
                }
                for doctor in found
            ],
        }


@tool_schema("Free times for a doctor on one day")
class AvailableSlotsView(AgentToolView):
    input_serializer = AvailableSlotsInput

    def run(self, doctor_id: int, date: date) -> Result:
        doctor = active_doctor(doctor_id)
        if doctor is None:
            return failed("I could not find that doctor.")
        slots = available_slots(doctor, date)
        if not slots:
            return failed(f"{doctor.display_name} has no free times on {spoken_day(date)}.")

        times = [spoken_time(slot.start) for slot in slots[:MAX_SPOKEN_SLOTS]]
        extra = len(slots) - len(times)
        more = f", and {extra} more later in the day" if extra else ""
        return {
            "success": True,
            "message": (
                f"{doctor.display_name} is free on {spoken_day(date)} at "
                f"{spoken_list(times)}{more}."
            ),
            "slots": [
                {"start": slot.start.isoformat(), "spoken": spoken_time(slot.start)}
                for slot in slots
            ],
        }


@tool_schema("Look up the caller by phone number")
class FindPatientView(AgentToolView):
    input_serializer = FindPatientInput
    needs_caller = True

    def run(self, patient: User) -> Result:
        upcoming = list(
            Appointment.objects.filter(
                patient=patient, status=Status.BOOKED, start__gt=timezone.now()
            ).select_related("doctor__user")[:3]
        )
        message = f"This is {patient.get_full_name()}."
        if upcoming:
            visits = spoken_list(
                [
                    f"{item.doctor.display_name} on {spoken_datetime(item.start)}"
                    for item in upcoming
                ]
            )
            message += f" Upcoming appointments: {visits}."
        return {
            "success": True,
            "message": message,
            "name": patient.get_full_name(),
            "upcoming_appointments": [
                {"id": item.pk, "doctor": item.doctor.display_name, "start": item.start.isoformat()}
                for item in upcoming
            ],
        }


@tool_schema("Book a free slot for the caller")
class BookAppointmentView(AgentToolView):
    input_serializer = BookAppointmentInput
    needs_caller = True

    def run(self, patient: User, doctor_id: int, start: datetime, reason: str = "") -> Result:
        doctor = active_doctor(doctor_id)
        if doctor is None:
            return failed("I could not find that doctor.")

        appointment = book_appointment(patient=patient, doctor=doctor, start=start, reason=reason)
        when = spoken_datetime(appointment.start)
        return {
            "success": True,
            "message": f"You are booked with {doctor.display_name} on {when}.",
            "appointment_id": appointment.pk,
        }


@tool_schema("Cancel one of the caller's appointments")
class CancelAppointmentView(AgentToolView):
    input_serializer = CancelAppointmentInput
    needs_caller = True

    def run(self, patient: User, appointment_id: int) -> Result:
        appointment = (
            Appointment.objects.select_related("doctor__user")
            .filter(pk=appointment_id, patient=patient)
            .first()
        )
        if appointment is None:
            return failed("I could not find that appointment for this caller.")

        cancel_appointment(appointment, by=patient)
        return {
            "success": True,
            "message": (
                f"Your appointment with {appointment.doctor.display_name} on "
                f"{spoken_datetime(appointment.start)} is cancelled."
            ),
        }
