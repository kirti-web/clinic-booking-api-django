from typing import Any

from rest_framework import serializers

from .models import Doctor, Specialty, WorkingHours


class SpecialtySerializer(serializers.ModelSerializer[Specialty]):
    class Meta:
        model = Specialty
        fields = ["id", "name", "description"]


class WorkingHoursSerializer(serializers.ModelSerializer[WorkingHours]):
    weekday_name = serializers.CharField(source="get_weekday_display", read_only=True)

    class Meta:
        model = WorkingHours
        fields = ["weekday", "weekday_name", "start_time", "end_time", "slot_minutes"]


class DoctorListSerializer(serializers.ModelSerializer[Doctor]):
    name = serializers.CharField(source="display_name", read_only=True)
    specialty = SpecialtySerializer(read_only=True)

    class Meta:
        model = Doctor
        fields = ["id", "name", "specialty", "consultation_fee", "years_experience"]


class DoctorDetailSerializer(DoctorListSerializer):
    working_hours = WorkingHoursSerializer(many=True, read_only=True)

    class Meta(DoctorListSerializer.Meta):
        fields = [*DoctorListSerializer.Meta.fields, "bio", "working_hours"]


class SlotQuerySerializer(serializers.Serializer[Any]):
    date = serializers.DateField()


class SlotSerializer(serializers.Serializer[Any]):
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()
