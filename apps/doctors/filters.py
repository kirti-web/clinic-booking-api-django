from django_filters import rest_framework as filters

from .models import Doctor


class DoctorFilter(filters.FilterSet):
    specialty = filters.NumberFilter(field_name="specialty_id")
    max_fee = filters.NumberFilter(field_name="consultation_fee", lookup_expr="lte")
    min_experience = filters.NumberFilter(field_name="years_experience", lookup_expr="gte")

    class Meta:
        model = Doctor
        fields = ["specialty", "max_fee", "min_experience"]
