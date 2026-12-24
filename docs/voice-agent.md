# Voice agent setup

Patients can book by phone through a voice AI platform such as Retell or Vapi. The platform handles
the call, the voice and the prompt. During the call it calls the endpoints below to read doctors and
free times and to book or cancel. Booking rules are the same as in the main API.

## Endpoints

All are `POST` and need the header `X-Agent-Key` (`VOICE_AGENT_API_KEY`, default
`local-voice-agent-key`).

| Endpoint                         | Arguments                        |
| -------------------------------- | -------------------------------- |
| `/api/agent/find-patient`        | none                             |
| `/api/agent/find-doctors`        | `specialty` and/or `name`        |
| `/api/agent/available-slots`     | `doctor_id`, `date` (YYYY-MM-DD) |
| `/api/agent/book-appointment`    | `doctor_id`, `start`, `reason`   |
| `/api/agent/cancel-appointment`  | `appointment_id`                 |

The body follows Retell's custom function format: the model's arguments go under `args` and the
call details under `call`. Vapi sends tool calls in a different shape, so it needs a small adapter
in front of these endpoints.

```bash
curl -X POST http://127.0.0.1:8000/api/agent/find-patient \
  -H "X-Agent-Key: local-voice-agent-key" -H "Content-Type: application/json" \
  -d '{"call": {"from_number": "+12025550110"}, "args": {}}'
```

Every response has `success` and a `message` written to be read out, plus the ids the agent needs
for the next step. A broken rule (slot taken, too late to cancel) returns `success: false` with the
reason instead of an HTTP error, so the agent can tell the caller. Malformed input returns 400.

## Caller identity

The patient is always the caller, matched by `call.from_number`. The endpoints take no patient id
from the model, so a caller cannot talk the agent into booking or cancelling for someone else.
Caller ID can still be spoofed, so a production setup should add a check such as date of birth
before changing bookings.

## Platform setup

1. Expose the API over HTTPS (for local testing, a tunnel such as ngrok).
2. Add one custom function per endpoint above, pointing at its URL, with the `X-Agent-Key` header
   and the arguments as parameters.
3. Paste a prompt like the one below.

## Sample prompt

```
You are the front desk assistant for a medical clinic. Be brief and friendly.

1. At the start of the call, run find_patient.
   If no record is found, explain that new patients need to register online first.
2. Ask which doctor or type of doctor they need, then run find_doctors.
3. Ask which day suits them and run available_slots. Offer two or three times.
4. Confirm the doctor, day and time, then run book_appointment.
5. To cancel, use an appointment id from find_patient and run cancel_appointment.

Always read back the "message" from each tool. Never invent doctors, times or ids.
Do not give medical advice. For emergencies, tell the caller to hang up and call 911.
```
