"""Authentication and account URLs (no trailing slashes)."""

from django.urls import path

from .profile_views import CandidateProfileMeView
from .views import (
    ChangePasswordView,
    DemoLoginView,
    ForgotPasswordView,
    GoogleLoginView,
    LoginView,
    LogoutView,
    MeView,
    RefreshTokenView,
    RegisterView,
    ResendVerificationView,
    ResetPasswordView,
    VerifyEmailView,
)

app_name = "accounts"

urlpatterns = [
    path("auth/register", RegisterView.as_view(), name="register"),
    path("auth/login", LoginView.as_view(), name="login"),
    path("auth/demo-login", DemoLoginView.as_view(), name="demo-login"),
    path("auth/refresh-token", RefreshTokenView.as_view(), name="refresh-token"),
    path("auth/logout", LogoutView.as_view(), name="logout"),
    path("auth/verify-email", VerifyEmailView.as_view(), name="verify-email"),
    path(
        "auth/resend-verification",
        ResendVerificationView.as_view(),
        name="resend-verification",
    ),
    path("auth/forgot-password", ForgotPasswordView.as_view(), name="forgot-password"),
    path("auth/reset-password", ResetPasswordView.as_view(), name="reset-password"),
    path(
        "auth/change-password",
        ChangePasswordView.as_view(),
        name="change-password",
    ),
    path("auth/google", GoogleLoginView.as_view(), name="google"),
    path("users/me", MeView.as_view(), name="me"),
    path("candidates/me", CandidateProfileMeView.as_view(), name="candidate-me"),
]
