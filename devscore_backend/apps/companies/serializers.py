"""Input/output serializers for the recruiter's company profile."""

from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator
from rest_framework import serializers

from apps.core.serializers import StrictInputSerializerMixin

from .models import Company

URL_VALIDATOR = URLValidator(schemes=["http", "https"])

COMPANY_PROTECTED_FIELDS = (
    "id",
    "owner",
    "logo_public_id",
    "credit_balance",
    "status",
    "deleted_at",
    "created_at",
    "updated_at",
    "logo",
)


class CompanyProfileUpdateSerializer(
    StrictInputSerializerMixin,
    serializers.Serializer,
):
    protected_fields = COMPANY_PROTECTED_FIELDS

    name = serializers.CharField(
        max_length=200,
        required=False,
        allow_blank=True,
    )
    website = serializers.CharField(
        max_length=255,
        required=False,
        allow_blank=True,
    )
    industry = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
    )
    size = serializers.ChoiceField(
        choices=Company.Size.choices,
        required=False,
        allow_blank=True,
    )
    description = serializers.CharField(
        max_length=2000,
        required=False,
        allow_blank=True,
        trim_whitespace=False,
    )
    logo_upload_id = serializers.UUIDField(
        required=False,
        allow_null=True,
        write_only=True,
    )

    def validate_name(self, value: str) -> str:
        name = value.strip()
        company: Company | None = self.context.get("company")
        if not name:
            if company is not None and company.name:
                raise serializers.ValidationError(
                    "Company name cannot be cleared once it is set."
                )
            raise serializers.ValidationError("Company name cannot be blank.")
        return name

    def validate_website(self, value: str) -> str:
        website = value.strip()
        if not website:
            return ""
        if not website.lower().startswith(("http://", "https://")):
            raise serializers.ValidationError(
                "Website must start with http:// or https://."
            )
        try:
            URL_VALIDATOR(website)
        except DjangoValidationError:
            raise serializers.ValidationError("Enter a valid website URL.")
        return website

    def validate_industry(self, value: str) -> str:
        return value.strip()


class CompanyLogoAssetSerializer(serializers.Serializer):
    url = serializers.URLField()


class CompanyProfileSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    logo = CompanyLogoAssetSerializer(allow_null=True)
    website = serializers.CharField(allow_blank=True)
    industry = serializers.CharField(allow_blank=True)
    size = serializers.CharField(allow_blank=True)
    description = serializers.CharField(allow_blank=True)
    credit_balance = serializers.IntegerField()
    status = serializers.CharField()
    updated_at = serializers.DateTimeField()
