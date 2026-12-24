from django_filters import rest_framework as filters

from .models import Appointment, Status


class AppointmentFilter(filters.FilterSet):
    status = filters.ChoiceFilter(choices=Status.choices)
    doctor = filters.NumberFilter(field_name="doctor_id")
    date = filters.DateFilter(field_name="start", lookup_expr="date")
    date_from = filters.DateFilter(field_name="start", lookup_expr="date__gte")
    date_to = filters.DateFilter(field_name="start", lookup_expr="date__lte")

    class Meta:
        model = Appointment
        fields = ["status", "doctor", "date", "date_from", "date_to"]
