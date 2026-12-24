import hmac
from typing import Any

from django.conf import settings
from rest_framework.permissions import BasePermission
from rest_framework.request import Request

AGENT_KEY_HEADER = "X-Agent-Key"


class HasAgentKey(BasePermission):
    message = f"Missing or invalid {AGENT_KEY_HEADER} header."

    def has_permission(self, request: Request, view: Any) -> bool:
        key = request.headers.get(AGENT_KEY_HEADER, "")
        # Constant time comparison, so the key can't be guessed from response timing.
        return hmac.compare_digest(key.encode(), settings.VOICE_AGENT_API_KEY.encode())
