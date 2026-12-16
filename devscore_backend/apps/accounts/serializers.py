"""Input validation and output shapes for authentication endpoints."""

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import Token

User = get_user_model()

ALLOWED_REGISTRATION_ROLES = (User.Role.CANDIDATE, User.Role.RECRUITER)
DEMO_ROLES = (User.Role.CANDIDATE, User.Role.RECRUITER, User.Role.ADMIN)


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "is_verified",
            "is_demo",
            "date_joined",
        ]
        read_only_fields = [
            "id",
            "email",
            "full_name",
            "role",
            "is_verified",
            "is_demo",
            "date_joined",
        ]


class UserUpdateSerializer(serializers.ModelSerializer):
    """Only names are editable on /users/me; account fields are locked."""

    PROTECTED_FIELDS = (
        "email",
        "role",
        "password",
        "is_demo",
        "is_active",
        "is_verified",
        "is_staff",
        "is_superuser",
    )

    class Meta:
        model = User
        fields = ["first_name", "last_name"]

    def validate(self, attrs: dict) -> dict:
        initial = getattr(self, "initial_data", {}) or {}
        if isinstance(initial, dict):
            forbidden = {
                field: ["This field cannot be changed."]
                for field in self.PROTECTED_FIELDS
                if field in initial
            }
            if forbidden:
                raise serializers.ValidationError(forbidden)
        return attrs


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(
        write_only=True, required=False, trim_whitespace=False
    )
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    role = serializers.ChoiceField(choices=ALLOWED_REGISTRATION_ROLES)

    def validate_email(self, value: str) -> str:
        email = value.strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return email

    def validate(self, attrs: dict) -> dict:
        password = attrs.get("password", "")
        confirm = attrs.get("password_confirm")
        if confirm is not None and confirm != password:
            raise serializers.ValidationError(
                {"password_confirm": "Passwords do not match."}
            )

        candidate = User(
            email=attrs.get("email", ""),
            first_name=attrs.get("first_name", ""),
            last_name=attrs.get("last_name", ""),
        )
        try:
            validate_password(password, user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})
        return attrs


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class DemoLoginSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=DEMO_ROLES)


class RefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class AuthTokenSerializer(TokenObtainPairSerializer):
    """Adds role and identity claims used by the Next.js proxy."""

    @classmethod
    def get_token(cls, user) -> Token:
        token = super().get_token(user)
        token["role"] = user.role
        token["email"] = user.email
        token["name"] = user.full_name
        return token
