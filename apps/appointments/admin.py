from django.contrib import admin

from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ["start", "doctor", "patient", "status", "created_at"]
    list_filter = ["status", "doctor__specialty", "doctor"]
    list_select_related = ["patient", "doctor__user", "doctor__specialty"]
    search_fields = [
        "patient__email",
        "patient__first_name",
        "patient__last_name",
        "doctor__user__last_name",
    ]
    date_hierarchy = "start"
    autocomplete_fields = ["patient", "doctor"]
    readonly_fields = ["created_at", "updated_at"]
    list_per_page = 50
