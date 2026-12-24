from django.contrib import admin
from django.db.models import Count, QuerySet
from django.http import HttpRequest

from .models import Doctor, Specialty, WorkingHours


@admin.register(Specialty)
class SpecialtyAdmin(admin.ModelAdmin):
    list_display = ["name", "doctor_count"]
    search_fields = ["name"]

    def get_queryset(self, request: HttpRequest) -> QuerySet[Specialty]:
        return super().get_queryset(request).annotate(doctor_total=Count("doctors"))

    @admin.display(description="Doctors", ordering="doctor_total")
    def doctor_count(self, obj: Specialty) -> int:
        return getattr(obj, "doctor_total", 0)


class WorkingHoursInline(admin.TabularInline):
    model = WorkingHours
    extra = 0


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = [
        "display_name",
        "specialty",
        "consultation_fee",
        "years_experience",
        "is_active",
    ]
    list_filter = ["specialty", "is_active"]
    list_select_related = ["user", "specialty"]
    search_fields = ["user__first_name", "user__last_name", "user__email"]
    autocomplete_fields = ["user"]
    inlines = [WorkingHoursInline]

    @admin.display(description="Name", ordering="user__last_name")
    def display_name(self, obj: Doctor) -> str:
        return obj.display_name
