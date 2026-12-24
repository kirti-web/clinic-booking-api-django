from django.db.models import QuerySet
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from .filters import DoctorFilter
from .models import Doctor, Specialty
from .serializers import (
    DoctorDetailSerializer,
    DoctorListSerializer,
    SlotQuerySerializer,
    SlotSerializer,
    SpecialtySerializer,
)
from .slots import available_slots


@extend_schema(tags=["doctors"])
class SpecialtyViewSet(viewsets.ReadOnlyModelViewSet[Specialty]):
    queryset = Specialty.objects.all()
    serializer_class = SpecialtySerializer
    permission_classes = [AllowAny]
    pagination_class = None
    filter_backends = []


@extend_schema_view(
    list=extend_schema(tags=["doctors"]),
    retrieve=extend_schema(tags=["doctors"]),
)
class DoctorViewSet(viewsets.ReadOnlyModelViewSet[Doctor]):
    permission_classes = [AllowAny]
    filterset_class = DoctorFilter
    search_fields = ["user__first_name", "user__last_name", "specialty__name"]
    ordering_fields = ["consultation_fee", "years_experience", "user__last_name"]

    def get_queryset(self) -> QuerySet[Doctor]:
        queryset = Doctor.objects.filter(is_active=True).select_related("user", "specialty")
        # Working hours are only shown on the detail page, so the list skips that query.
        if self.action != "list":
            queryset = queryset.prefetch_related("working_hours")
        return queryset

    def get_serializer_class(self) -> type[BaseSerializer[Doctor]]:
        if self.action == "list":
            return DoctorListSerializer
        return DoctorDetailSerializer

    @extend_schema(
        tags=["doctors"],
        summary="Free slots for one day",
        parameters=[OpenApiParameter("date", OpenApiTypes.DATE, required=True)],
        responses=SlotSerializer(many=True),
    )
    @action(detail=True, methods=["get"], pagination_class=None, filter_backends=[])
    def slots(self, request: Request, pk: str | None = None) -> Response:
        doctor = self.get_object()
        query = SlotQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        slots = available_slots(doctor, query.validated_data["date"])
        return Response(SlotSerializer(slots, many=True).data)
