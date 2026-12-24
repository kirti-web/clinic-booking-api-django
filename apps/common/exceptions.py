from typing import Any

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.serializers import as_serializer_error
from rest_framework.views import exception_handler


# Every error is {"code", "message"}, plus "errors" for validation failures.
def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    # Services raise Django exceptions so they stay usable outside of DRF.
    if isinstance(exc, DjangoValidationError):
        exc = exceptions.ValidationError(detail=as_serializer_error(exc))
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied(*exc.args)
    elif isinstance(exc, Http404):
        exc = exceptions.NotFound(*exc.args)

    response = exception_handler(exc, context)
    if response is None or not isinstance(exc, exceptions.APIException):
        return response

    if isinstance(exc, exceptions.ValidationError):
        response.data = {
            "code": "validation_error",
            "message": "Some of the submitted data is invalid.",
            "errors": response.data,
        }
    else:
        data = response.data if isinstance(response.data, dict) else {}
        codes = exc.get_codes()
        code = data.get("code") or (codes if isinstance(codes, str) else exc.default_code)
        response.data = {"code": str(code), "message": str(data.get("detail", exc.detail))}
    return response
