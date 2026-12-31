"""Company profile update services with verified asset attachment."""

from __future__ import annotations

from typing import Any

from django.db import transaction
from rest_framework.exceptions import PermissionDenied

from apps.core.models import UploadIntent
from apps.core.uploads import (
    LOGO_TRANSFORMATION,
    consume_intent,
    image_url_or_none,
    lock_intent_for_attach,
    schedule_asset_deletion,
    verify_upload_for_attach,
)

from .models import Company
from .serializers import CompanyProfileSerializer

COMPANY_TEXT_FIELDS = ("name", "website", "industry", "size", "description")

SUSPENDED_COMPANY_MESSAGE = (
    "Your company account is suspended. Contact support to make changes."
)


def ensure_company_active(company: Company) -> None:
    """Block mutations while a company account is suspended."""
    if company.status != Company.Status.ACTIVE:
        raise PermissionDenied(SUSPENDED_COMPANY_MESSAGE)


def build_company_data(company: Company) -> dict[str, Any]:
    logo_url = image_url_or_none(company.logo_public_id, LOGO_TRANSFORMATION)
    return {
        "id": company.id,
        "name": company.name,
        "logo": {"url": logo_url} if logo_url else None,
        "website": company.website,
        "industry": company.industry,
        "size": company.size,
        "description": company.description,
        "credit_balance": company.credit_balance,
        "status": company.status,
        "updated_at": company.updated_at,
    }


def serialize_company_profile(company: Company) -> dict[str, Any]:
    return CompanyProfileSerializer(build_company_data(company)).data


def update_company_profile(
    user: Any,
    company: Company,
    validated_data: dict[str, Any],
) -> dict[str, Any]:
    """Update company fields and verify/attach/detach any logo upload ID.

    Returns serialized company data so CDN URL generation failures roll back.
    """
    data = dict(validated_data)
    logo_action_present = "logo_upload_id" in data
    logo_upload_id = data.pop("logo_upload_id", None)

    verified_logo = None
    if logo_action_present and logo_upload_id is not None:
        verified_logo = verify_upload_for_attach(
            user=user,
            upload_id=logo_upload_id,
            purpose=UploadIntent.Purpose.COMPANY_LOGO,
            field_name="logo_upload_id",
        )

    with transaction.atomic():
        locked = Company.objects.select_for_update().get(pk=company.pk)
        logo_intent = None
        if verified_logo is not None:
            logo_intent = lock_intent_for_attach(
                user=user,
                intent_id=verified_logo[0].pk,
                purpose=UploadIntent.Purpose.COMPANY_LOGO,
                field_name="logo_upload_id",
            )

        for field in COMPANY_TEXT_FIELDS:
            if field in data:
                setattr(locked, field, data[field])

        if logo_action_present:
            previous_logo = locked.logo_public_id
            if logo_upload_id is None:
                locked.logo_public_id = ""
                schedule_asset_deletion(
                    previous_logo,
                    resource_type=UploadIntent.ResourceType.IMAGE,
                    delivery_type=UploadIntent.DeliveryType.UPLOAD,
                )
            else:
                assert logo_intent is not None
                if previous_logo and previous_logo != logo_intent.public_id:
                    schedule_asset_deletion(
                        previous_logo,
                        resource_type=UploadIntent.ResourceType.IMAGE,
                        delivery_type=UploadIntent.DeliveryType.UPLOAD,
                    )
                locked.logo_public_id = logo_intent.public_id

        locked.save()
        if logo_intent is not None:
            consume_intent(logo_intent, field_name="logo_upload_id")

        return build_company_data(locked)
