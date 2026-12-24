from typing import Any

from rest_framework import serializers


class FindDoctorsInput(serializers.Serializer[Any]):
    specialty = serializers.CharField(required=False, allow_blank=True, max_length=80)
    name = serializers.CharField(required=False, allow_blank=True, max_length=80)


class AvailableSlotsInput(serializers.Serializer[Any]):
    doctor_id = serializers.IntegerField()
    date = serializers.DateField()


class CallInput(serializers.Serializer[Any]):
    from_number = serializers.CharField(max_length=32)


class FindPatientInput(serializers.Serializer[Any]):
    pass


class BookAppointmentInput(serializers.Serializer[Any]):
    doctor_id = serializers.IntegerField()
    start = serializers.DateTimeField()
    reason = serializers.CharField(required=False, allow_blank=True, max_length=500)


class CancelAppointmentInput(serializers.Serializer[Any]):
    appointment_id = serializers.IntegerField()
