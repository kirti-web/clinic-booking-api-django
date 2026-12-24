# Clinic Booking API

Django REST API for booking doctor appointments. Patients book free slots, doctors manage their
schedule and admins manage the clinic. It also exposes endpoints for a phone voice agent.

<img src="docs/swagger.png" alt="Swagger UI" width="720">

## Features

- Appointment slots generated from each doctor's working hours, skipping booked and past times
- Patient, doctor and admin roles with JWT auth, where patients and doctors see only their own appointments
- Double booking blocked at the database level, even with simultaneous requests
- 24-hour cancellation notice and visit outcome rules in `apps/appointments/services.py`
- Voice agent endpoints so Retell or Vapi can book and cancel by phone ([setup](docs/voice-agent.md))

## Run locally

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
make dev
```

Open http://127.0.0.1:8000/docs and log in with `admin@example.com` / `Password123!`.
Other demo users: `dr.mitchell@example.com` and `olivia.bennett@example.com`, same password.

## Tests

```bash
make test
make lint
```

## Stack

Django 6.1, Django REST Framework, Simple JWT, drf-spectacular, SQLite, pytest
