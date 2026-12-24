from django.urls import path
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import MeView, RegisterView

auth_tag = extend_schema_view(post=extend_schema(tags=["auth"]))

urlpatterns = [
    path("auth/register", RegisterView.as_view(), name="register"),
    path("auth/token", auth_tag(TokenObtainPairView).as_view(), name="token-obtain"),
    path("auth/token/refresh", auth_tag(TokenRefreshView).as_view(), name="token-refresh"),
    path("me", MeView.as_view(), name="me"),
]
