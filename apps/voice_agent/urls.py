from django.urls import path

from . import views

urlpatterns = [
    path("agent/find-doctors", views.FindDoctorsView.as_view(), name="agent-find-doctors"),
    path("agent/available-slots", views.AvailableSlotsView.as_view(), name="agent-slots"),
    path("agent/find-patient", views.FindPatientView.as_view(), name="agent-find-patient"),
    path("agent/book-appointment", views.BookAppointmentView.as_view(), name="agent-book"),
    path("agent/cancel-appointment", views.CancelAppointmentView.as_view(), name="agent-cancel"),
]
