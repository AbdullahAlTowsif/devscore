"""Thin authentication views: validate input, call services, return envelopes."""

from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.core.throttling import (
    ChangePasswordRateThrottle,
    DemoLoginRateThrottle,
    ForgotPasswordRateThrottle,
    GoogleLoginRateThrottle,
    LoginRateThrottle,
    PasswordResetRateThrottle,
    RefreshRateThrottle,
    RegisterRateThrottle,
    ResendVerificationRateThrottle,
    VerifyEmailRateThrottle,
)

from .serializers import (
    AuthResponseSerializer,
    ChangePasswordSerializer,
    DemoLoginSerializer,
    EmailOnlySerializer,
    GoogleLoginSerializer,
    LoginSerializer,
    LogoutSerializer,
    RefreshSerializer,
    RegisterResponseSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
    UserResponseSerializer,
    UserSerializer,
    UserUpdateSerializer,
    VerifyEmailSerializer,
)
from .services import (
    authenticate_user,
    change_password,
    demo_login,
    ensure_not_demo,
    google_login,
    issue_tokens_for_user,
    logout_user,
    refresh_tokens,
    register_user,
    request_password_reset,
    resend_verification_email,
    reset_password,
    verify_email_token,
)


def _envelope(data: Any, message: str, status_code: int = 200) -> Response:
    return Response(
        {"success": True, "message": message, "data": data},
        status=status_code,
    )


def _auth_payload(user, tokens: dict[str, str]) -> dict:
    return {
        "user": UserSerializer(user).data,
        "access": tokens["access"],
        "refresh": tokens["refresh"],
    }


class RegisterView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [RegisterRateThrottle]

    @extend_schema(request=RegisterSerializer, responses={201: RegisterResponseSerializer})
    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = register_user(
            email=data["email"],
            password=data["password"],
            role=data["role"],
            first_name=data.get("first_name", ""),
            last_name=data.get("last_name", ""),
        )
        return _envelope(
            {
                "user": UserSerializer(user).data,
                "verification_required": True,
            },
            "Account created. Check your email to verify your address.",
            status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]

    @extend_schema(request=LoginSerializer, responses={200: AuthResponseSerializer})
    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate_user(
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
        )
        tokens = issue_tokens_for_user(user)
        return _envelope(_auth_payload(user, tokens), "Logged in successfully.")


class DemoLoginView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [DemoLoginRateThrottle]

    @extend_schema(request=DemoLoginSerializer, responses={200: AuthResponseSerializer})
    def post(self, request: Request) -> Response:
        serializer = DemoLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, tokens = demo_login(role=serializer.validated_data["role"])
        return _envelope(_auth_payload(user, tokens), "Demo login successful.")


class RefreshTokenView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [RefreshRateThrottle]

    @extend_schema(request=RefreshSerializer, responses={200: None})
    def post(self, request: Request) -> Response:
        serializer = RefreshSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tokens = refresh_tokens(refresh=serializer.validated_data["refresh"])
        return Response(tokens)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=LogoutSerializer, responses={200: None})
    def post(self, request: Request) -> Response:
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        logout_user(user=request.user, refresh=serializer.validated_data["refresh"])
        return _envelope({}, "Logged out successfully.")


class VerifyEmailView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [VerifyEmailRateThrottle]

    @extend_schema(
        request=VerifyEmailSerializer,
        responses={200: UserResponseSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = verify_email_token(token=serializer.validated_data["token"])
        return _envelope(
            {"user": UserSerializer(user).data},
            "Email verified successfully. You can now log in.",
        )


class ResendVerificationView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [ResendVerificationRateThrottle]

    @extend_schema(request=EmailOnlySerializer, responses={200: None})
    def post(self, request: Request) -> Response:
        serializer = EmailOnlySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        resend_verification_email(email=serializer.validated_data["email"])
        return _envelope(
            {},
            "If an account exists for that email, a verification email has been sent.",
        )


class ForgotPasswordView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [ForgotPasswordRateThrottle]

    @extend_schema(request=EmailOnlySerializer, responses={200: None})
    def post(self, request: Request) -> Response:
        serializer = EmailOnlySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request_password_reset(email=serializer.validated_data["email"])
        return _envelope(
            {},
            "If an account exists for that email, a password reset link has been sent.",
        )


class ResetPasswordView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [PasswordResetRateThrottle]

    @extend_schema(request=ResetPasswordSerializer, responses={200: None})
    def post(self, request: Request) -> Response:
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        reset_password(token=data["token"], password=data["password"])
        return _envelope(
            {},
            "Password reset successfully. You can now log in.",
        )


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ChangePasswordRateThrottle]

    @extend_schema(
        request=ChangePasswordSerializer,
        responses={200: AuthResponseSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, tokens = change_password(
            request.user,
            current_password=serializer.validated_data["current_password"],
            new_password=serializer.validated_data["new_password"],
        )
        return _envelope(
            _auth_payload(user, tokens),
            "Password changed successfully.",
        )


class GoogleLoginView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [GoogleLoginRateThrottle]

    @extend_schema(request=GoogleLoginSerializer, responses={200: AuthResponseSerializer})
    def post(self, request: Request) -> Response:
        serializer = GoogleLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user, tokens = google_login(
            id_token=data["id_token"],
            role=data.get("role"),
        )
        return _envelope(_auth_payload(user, tokens), "Logged in with Google.")


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: UserSerializer})
    def get(self, request: Request) -> Response:
        return Response(UserSerializer(request.user).data)

    @extend_schema(request=UserUpdateSerializer, responses={200: UserSerializer})
    def patch(self, request: Request) -> Response:
        if request.user.is_demo:
            ensure_not_demo(request.user, "update their profile")
        serializer = UserUpdateSerializer(
            request.user, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data)
