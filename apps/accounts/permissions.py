from typing import Any

from rest_framework.exceptions import NotAuthenticated
from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from .models import Role, User


def current_user(request: Request) -> User:
    user = request.user
    if not isinstance(user, User):
        raise NotAuthenticated()
    return user


# Clinic admins pass every role check.
class RolePermission(BasePermission):
    roles: tuple[Role, ...] = ()

    def has_permission(self, request: Request, view: Any) -> bool:
        user = request.user
        if not isinstance(user, User) or not user.is_active:
            return False
        return user.is_admin or user.role in self.roles


class IsPatientOrAdmin(RolePermission):
    roles = (Role.PATIENT,)


class IsDoctorOrAdmin(RolePermission):
    roles = (Role.DOCTOR,)
