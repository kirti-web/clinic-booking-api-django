from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.permissions import IsDoctorOrAdmin, IsPatientOrAdmin, current_user

from . import services
from .filters import AppointmentFilter
from .models import Appointment, Status
from .serializers import AppointmentCreateSerializer, AppointmentSerializer


@extend_schema_view(
    list=extend_schema(
        summary="List appointments",
        description="Patients see their own bookings, doctors their schedule, admins everything.",
    ),
    create=extend_schema(
        summary="Book an appointment",
        request=AppointmentCreateSerializer,
        responses={201: AppointmentSerializer},
    ),
)
@extend_schema(tags=["appointments"])
class AppointmentViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet[Appointment],
):
    serializer_class = AppointmentSerializer
    filterset_class = AppointmentFilter
    ordering_fields = ["start", "created_at"]
    ordering = ["start"]

    def get_queryset(self) -> QuerySet[Appointment]:
        if getattr(self, "swagger_fake_view", False):  # schema generation has no user
            return Appointment.objects.none()
        user = current_user(self.request)
        return Appointment.objects.visible_to(user).select_related(
            "patient", "doctor__user", "doctor__specialty"
        )

    def get_permissions(self) -> list[BasePermission]:
        if self.action == "create":
            return [IsPatientOrAdmin()]
        return [IsAuthenticated()]

    def create(self, request: Request, *args: object, **kwargs: object) -> Response:
        serializer = AppointmentCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        # The view only validates input. Booking rules are applied in the service.
        appointment = services.book_appointment(**serializer.validated_data)
        return Response(AppointmentSerializer(appointment).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=None, responses=AppointmentSerializer)
    @action(detail=True, methods=["post"], permission_classes=[IsPatientOrAdmin])
    def cancel(self, request: Request, pk: str | None = None) -> Response:
        appointment = services.cancel_appointment(self.get_object(), by=current_user(request))
        return Response(AppointmentSerializer(appointment).data)

    @extend_schema(request=None, responses=AppointmentSerializer)
    @action(detail=True, methods=["post"], permission_classes=[IsDoctorOrAdmin])
    def complete(self, request: Request, pk: str | None = None) -> Response:
        return self._record_outcome(request, Status.COMPLETED)

    @extend_schema(request=None, responses=AppointmentSerializer)
    @action(
        detail=True,
        methods=["post"],
        url_path="no-show",
        permission_classes=[IsDoctorOrAdmin],
    )
    def no_show(self, request: Request, pk: str | None = None) -> Response:
        return self._record_outcome(request, Status.NO_SHOW)

    def _record_outcome(self, request: Request, outcome: Status) -> Response:
        appointment = services.record_outcome(
            self.get_object(), by=current_user(request), status=outcome
        )
        return Response(AppointmentSerializer(appointment).data)
