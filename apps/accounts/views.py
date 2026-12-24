from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny

from .models import User
from .permissions import current_user
from .serializers import RegisterSerializer, UserSerializer


@extend_schema(
    tags=["auth"],
    description="Creates a patient account. Clinic staff create doctor and admin accounts.",
)
class RegisterView(generics.CreateAPIView[User]):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]
    authentication_classes = []


@extend_schema(tags=["auth"])
class MeView(generics.RetrieveUpdateAPIView[User]):
    serializer_class = UserSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self) -> User:
        return current_user(self.request)
