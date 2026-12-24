from typing import Any

from rest_framework import serializers

from apps.accounts.models import Role, User
from apps.doctors.models import Doctor

from .models import Appointment


class AppointmentDoctorSerializer(serializers.ModelSerializer[Doctor]):
    name = serializers.CharField(source="display_name")
    specialty = serializers.CharField(source="specialty.name")

    class Meta:
        model = Doctor
        fields = ["id", "name", "specialty"]


class AppointmentPatientSerializer(serializers.ModelSerializer[User]):
    name = serializers.CharField(source="get_full_name")

    class Meta:
        model = User
        fields = ["id", "name", "email", "phone"]


class AppointmentSerializer(serializers.ModelSerializer[Appointment]):
    doctor = AppointmentDoctorSerializer(read_only=True)
    patient = AppointmentPatientSerializer(read_only=True)

    class Meta:
        model = Appointment
        fields = ["id", "doctor", "patient", "start", "end", "status", "reason", "created_at"]
        read_only_fields = fields


class AppointmentCreateSerializer(serializers.Serializer[Appointment]):
    doctor = serializers.PrimaryKeyRelatedField(queryset=Doctor.objects.filter(is_active=True))
    start = serializers.DateTimeField()
    reason = serializers.CharField(required=False, allow_blank=True, max_length=500)
    patient = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=Role.PATIENT),
        required=False,
        help_text="Admins only: book on behalf of this patient.",
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        user: User = self.context["request"].user
        if user.is_admin:
            if "patient" not in attrs:
                raise serializers.ValidationError({"patient": "Choose the patient to book for."})
        else:
            attrs["patient"] = user
        return attrs
