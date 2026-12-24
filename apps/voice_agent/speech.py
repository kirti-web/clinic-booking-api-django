from datetime import date, datetime

from django.utils import timezone


# Helpers that turn data into short phrases a voice agent can read out naturally.
def spoken_time(value: datetime) -> str:
    local = timezone.localtime(value)
    hour = local.hour % 12 or 12
    minutes = f":{local.minute:02d}" if local.minute else ""
    return f"{hour}{minutes} {'AM' if local.hour < 12 else 'PM'}"


def spoken_day(value: date) -> str:
    return f"{value:%A, %B} {value.day}"


def spoken_datetime(value: datetime) -> str:
    return f"{spoken_day(timezone.localtime(value).date())} at {spoken_time(value)}"


def spoken_list(items: list[str]) -> str:
    if len(items) < 3:
        return " and ".join(items)
    return f"{', '.join(items[:-1])} and {items[-1]}"


def phone_digits(value: str) -> str:
    return "".join(char for char in value if char.isdigit())


def same_phone(a: str, b: str) -> bool:
    # Callers may come through with or without the country code.
    shorter, longer = sorted((phone_digits(a), phone_digits(b)), key=len)
    return len(shorter) >= 10 and longer.endswith(shorter)
