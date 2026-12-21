from __future__ import annotations

import uuid
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.companies.models import Company
from apps.core.integrations.cloudinary import (
    CloudinaryServiceError,
    CloudinaryVerificationError,
    VerifiedAsset,
)
from apps.core.models import UploadIntent

pytestmark = pytest.mark.django_db

FAKE_CLOUDINARY_URL = "cloudinary://testkey:testsecret@testcloud"


@pytest.fixture(autouse=True)
def test_settings(settings):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "devscore-company-tests",
        }
    }
    settings.CLOUDINARY_URL = FAKE_CLOUDINARY_URL
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def recruiter():
    return User.objects.create_user(
        email="recruiter@example.com",
        password="StrongPass123!",
        role=User.Role.RECRUITER,
        is_verified=True,
    )


@pytest.fixture
def other_recruiter():
    return User.objects.create_user(
        email="other-recruiter@example.com",
        password="StrongPass123!",
        role=User.Role.RECRUITER,
        is_verified=True,
    )


def _logo_intent(user, **overrides):
    defaults = {
        "purpose": UploadIntent.Purpose.COMPANY_LOGO,
        "public_id": f"devscore/company_logo/{user.id}/{uuid.uuid4().hex}",
        "resource_type": UploadIntent.ResourceType.IMAGE,
        "delivery_type": UploadIntent.DeliveryType.UPLOAD,
        "allowed_formats": ["jpg", "jpeg", "png", "webp"],
        "max_bytes": 2 * 1024 * 1024,
        "original_filename": "logo.png",
        "expires_at": timezone.now() + timedelta(minutes=10),
    }
    defaults.update(overrides)
    return UploadIntent.objects.create(user=user, **defaults)


def _verified_for(intent, *, format="png", bytes=1024, **overrides):
    payload = {
        "public_id": intent.public_id,
        "format": format,
        "bytes": bytes,
        "resource_type": intent.resource_type,
        "delivery_type": intent.delivery_type,
        "created_at": timezone.now(),
    }
    payload.update(overrides)
    return VerifiedAsset(**payload)


def _error_fields(response):
    return {error["field"] for error in response.json()["errors"]}


class TestCompanyProfileEndpoint:
    def test_get_auto_creates_company_with_three_credits(
        self, api_client, recruiter
    ):
        assert not Company.objects.filter(owner=recruiter).exists()
        api_client.force_authenticate(recruiter)

        response = api_client.get("/api/v1/companies/me")

        assert response.status_code == 200, response.json()
        assert response["Cache-Control"] == "no-store"
        body = response.json()
        assert body["success"] is True
        data = body["data"]
        assert set(data) == {
            "id",
            "name",
            "logo",
            "website",
            "industry",
            "size",
            "description",
            "credit_balance",
            "status",
            "updated_at",
        }
        assert data["name"] == ""
        assert data["logo"] is None
        assert data["website"] == ""
        assert data["industry"] == ""
        assert data["size"] == ""
        assert data["description"] == ""
        assert data["credit_balance"] == 3
        assert data["status"] == Company.Status.ACTIVE

        company = Company.objects.get(owner=recruiter)
        assert str(company.id) == data["id"]
        assert company.credit_balance == 3

    def test_get_existing_company_does_not_regrant_credits(
        self, api_client, recruiter
    ):
        Company.objects.create(owner=recruiter, name="Acme", credit_balance=1)
        api_client.force_authenticate(recruiter)

        response = api_client.get("/api/v1/companies/me")

        assert response.status_code == 200
        assert response.json()["data"]["credit_balance"] == 1
        company = Company.objects.get(owner=recruiter)
        assert company.credit_balance == 1
        assert Company.objects.filter(owner=recruiter).count() == 1

    def test_patch_updates_and_normalizes_company_fields(
        self, api_client, recruiter
    ):
        api_client.force_authenticate(recruiter)
        payload = {
            "name": "  Acme Labs  ",
            "website": "  https://acme.example.com  ",
            "industry": "  Software  ",
            "size": Company.Size.ELEVEN_TO_FIFTY,
            "description": "We build APIs.\nAnd tests.",
        }
        response = api_client.patch("/api/v1/companies/me", payload, format="json")

        assert response.status_code == 200, response.json()
        assert response["Cache-Control"] == "no-store"
        data = response.json()["data"]
        assert data["name"] == "Acme Labs"
        assert data["website"] == "https://acme.example.com"
        assert data["industry"] == "Software"
        assert data["size"] == "11-50"
        assert data["description"] == "We build APIs.\nAnd tests."
        assert data["credit_balance"] == 3
        assert data["status"] == Company.Status.ACTIVE

        company = Company.objects.get(owner=recruiter)
        assert company.name == "Acme Labs"
        assert company.website == "https://acme.example.com"
        assert company.industry == "Software"
        assert company.size == "11-50"
        assert company.description == "We build APIs.\nAnd tests."

    def test_partial_patch_leaves_other_fields_unchanged(
        self, api_client, recruiter
    ):
        Company.objects.create(
            owner=recruiter,
            name="Acme",
            website="https://acme.example.com",
            industry="Software",
            size=Company.Size.ONE_TO_TEN,
        )
        api_client.force_authenticate(recruiter)
        response = api_client.patch(
            "/api/v1/companies/me", {"description": "Updated"}, format="json"
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["description"] == "Updated"
        assert data["name"] == "Acme"
        assert data["website"] == "https://acme.example.com"
        assert data["industry"] == "Software"
        assert data["size"] == "1-10"

    @pytest.mark.parametrize(
        "payload, field",
        [
            ({"credit_balance": 100}, "credit_balance"),
            ({"status": "suspended"}, "status"),
            ({"owner": "someone"}, "owner"),
            ({"logo_public_id": "client/id"}, "logo_public_id"),
            ({"deleted_at": "2026-01-01T00:00:00Z"}, "deleted_at"),
            ({"id": "00000000-0000-0000-0000-000000000000"}, "id"),
            ({"logo": {"url": "https://example.com/logo.png"}}, "logo"),
            ({"unknown": "value"}, "unknown"),
        ],
    )
    def test_protected_and_unknown_fields_are_rejected(
        self, api_client, recruiter, payload, field
    ):
        company = Company.objects.create(owner=recruiter, name="Original")
        api_client.force_authenticate(recruiter)
        response = api_client.patch(
            "/api/v1/companies/me", payload, format="json"
        )
        assert response.status_code == 400
        assert response.json()["success"] is False
        assert field in _error_fields(response)
        company.refresh_from_db()
        assert company.name == "Original"
        assert company.credit_balance == 3
        assert company.status == Company.Status.ACTIVE
        assert company.logo_public_id == ""

    @pytest.mark.parametrize(
        "payload, field",
        [
            ({"name": ""}, "name"),
            ({"name": "   "}, "name"),
            ({"name": "x" * 201}, "name"),
            ({"website": "javascript:alert(1)"}, "website"),
            ({"website": "ftp://example.com"}, "website"),
            ({"website": "not a url"}, "website"),
            ({"website": "https://example.com/" + "x" * 250}, "website"),
            ({"industry": "x" * 101}, "industry"),
            ({"size": "999"}, "size"),
            ({"description": "x" * 2001}, "description"),
            ({"logo_upload_id": "not-a-uuid"}, "logo_upload_id"),
        ],
    )
    def test_invalid_company_fields_are_rejected(
        self, api_client, recruiter, payload, field
    ):
        api_client.force_authenticate(recruiter)
        response = api_client.patch(
            "/api/v1/companies/me", payload, format="json"
        )
        assert response.status_code == 400
        assert response.json()["success"] is False
        assert field in _error_fields(response)
        company = Company.objects.get(owner=recruiter)
        assert company.name == ""

    @pytest.mark.parametrize("value", ["", "   "])
    def test_set_company_name_cannot_be_cleared(
        self, api_client, recruiter, value
    ):
        Company.objects.create(owner=recruiter, name="Acme")
        api_client.force_authenticate(recruiter)
        response = api_client.patch(
            "/api/v1/companies/me", {"name": value}, format="json"
        )
        assert response.status_code == 400
        assert "name" in _error_fields(response)
        assert Company.objects.get(owner=recruiter).name == "Acme"

    def test_website_accepts_http_and_optional_blank(self, api_client, recruiter):
        api_client.force_authenticate(recruiter)
        response = api_client.patch(
            "/api/v1/companies/me",
            {"website": "http://example.com"},
            format="json",
        )
        assert response.status_code == 200
        assert response.json()["data"]["website"] == "http://example.com"

        response = api_client.patch(
            "/api/v1/companies/me", {"website": ""}, format="json"
        )
        assert response.status_code == 200
        assert response.json()["data"]["website"] == ""

    def test_logo_upload_is_verified_attached_and_consumed(
        self, api_client, recruiter
    ):
        intent = _logo_intent(recruiter)
        asset = _verified_for(intent, format="png", bytes=2048)
        api_client.force_authenticate(recruiter)

        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            return_value=asset,
        ) as verify:
            response = api_client.patch(
                "/api/v1/companies/me",
                {
                    "name": "With logo",
                    "logo_upload_id": str(intent.id),
                },
                format="json",
            )
            assert verify.call_count == 1

        assert response.status_code == 200, response.json()
        assert response["Cache-Control"] == "no-store"
        data = response.json()["data"]
        assert data["logo"]["url"].startswith(
            "https://res.cloudinary.com/testcloud/image/upload/"
        )
        assert "c_fit" in data["logo"]["url"]
        assert "w_256" in data["logo"]["url"]
        assert "h_256" in data["logo"]["url"]
        assert "logo_public_id" not in data
        assert "logo_upload_id" not in data
        assert "testsecret" not in response.content.decode()

        intent.refresh_from_db()
        assert intent.consumed_at is not None
        company = Company.objects.get(owner=recruiter)
        assert company.logo_public_id == intent.public_id
        assert company.name == "With logo"

    def test_replacing_logo_cleans_up_old_asset_after_commit(
        self, api_client, recruiter, django_capture_on_commit_callbacks
    ):
        first = _logo_intent(recruiter)
        second = _logo_intent(recruiter)
        api_client.force_authenticate(recruiter)
        assets = {
            first.public_id: _verified_for(first, format="png"),
            second.public_id: _verified_for(second, format="jpg"),
        }
        destroyed = []
        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            lambda intent_arg: assets[intent_arg.public_id],
        ), patch(
            "apps.core.integrations.cloudinary.destroy_asset",
            lambda public_id, **kwargs: destroyed.append((public_id, kwargs)),
        ):
            first_response = api_client.patch(
                "/api/v1/companies/me",
                {"logo_upload_id": str(first.id)},
                format="json",
            )
            assert first_response.status_code == 200

            with django_capture_on_commit_callbacks(execute=True):
                second_response = api_client.patch(
                    "/api/v1/companies/me",
                    {"logo_upload_id": str(second.id)},
                    format="json",
                )
            assert second_response.status_code == 200

        assert len(destroyed) == 1
        assert destroyed[0][0] == first.public_id
        assert destroyed[0][1] == {
            "resource_type": "image",
            "delivery_type": "upload",
        }
        company = Company.objects.get(owner=recruiter)
        assert company.logo_public_id == second.public_id

    def test_removing_logo_is_explicit_null_and_cleans_up(
        self, api_client, recruiter, django_capture_on_commit_callbacks
    ):
        intent = _logo_intent(recruiter)
        company = Company.objects.create(
            owner=recruiter,
            name="Keep me",
            logo_public_id=intent.public_id,
        )
        api_client.force_authenticate(recruiter)
        destroyed = []
        with patch(
            "apps.core.integrations.cloudinary.destroy_asset",
            lambda public_id, **kwargs: destroyed.append((public_id, kwargs)),
        ):
            with django_capture_on_commit_callbacks(execute=True):
                response = api_client.patch(
                    "/api/v1/companies/me",
                    {"logo_upload_id": None},
                    format="json",
                )

        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert data["logo"] is None
        assert data["name"] == "Keep me"
        company.refresh_from_db()
        assert company.logo_public_id == ""
        assert destroyed == [
            (
                intent.public_id,
                {"resource_type": "image", "delivery_type": "upload"},
            )
        ]

    def test_omitting_logo_upload_id_leaves_current_logo_unchanged(
        self, api_client, recruiter, django_capture_on_commit_callbacks
    ):
        intent = _logo_intent(recruiter)
        Company.objects.create(
            owner=recruiter, logo_public_id=intent.public_id
        )
        api_client.force_authenticate(recruiter)
        destroyed = []
        with patch(
            "apps.core.integrations.cloudinary.destroy_asset",
            lambda public_id, **kwargs: destroyed.append(public_id),
        ):
            with django_capture_on_commit_callbacks(execute=True):
                response = api_client.patch(
                    "/api/v1/companies/me",
                    {"industry": "Updated"},
                    format="json",
                )
        assert response.status_code == 200
        company = Company.objects.get(owner=recruiter)
        assert company.logo_public_id == intent.public_id
        assert company.industry == "Updated"
        assert destroyed == []

    def test_failed_logo_cleanup_does_not_fail_save(
        self, api_client, recruiter, django_capture_on_commit_callbacks
    ):
        intent = _logo_intent(recruiter)
        Company.objects.create(
            owner=recruiter, logo_public_id=intent.public_id
        )
        api_client.force_authenticate(recruiter)
        with patch(
            "apps.core.integrations.cloudinary.destroy_asset",
            lambda public_id, **kwargs: (_ for _ in ()).throw(
                RuntimeError("down")
            ),
        ):
            with django_capture_on_commit_callbacks(execute=True):
                response = api_client.patch(
                    "/api/v1/companies/me",
                    {"logo_upload_id": None},
                    format="json",
                )
        assert response.status_code == 200
        assert Company.objects.get(owner=recruiter).logo_public_id == ""

    def test_wrong_owner_intent_rejected_before_cloudinary(
        self, api_client, recruiter, other_recruiter
    ):
        intent = _logo_intent(other_recruiter)
        api_client.force_authenticate(recruiter)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset"
        ) as verify:
            response = api_client.patch(
                "/api/v1/companies/me",
                {"name": "Must roll back", "logo_upload_id": str(intent.id)},
                format="json",
            )
            assert verify.call_count == 0

        assert response.status_code == 400
        assert "logo_upload_id" in _error_fields(response)
        company = Company.objects.get(owner=recruiter)
        assert company.name == ""
        assert company.logo_public_id == ""
        intent.refresh_from_db()
        assert intent.consumed_at is None

    @pytest.mark.parametrize(
        "overrides",
        [
            {"purpose": UploadIntent.Purpose.CANDIDATE_AVATAR},
            {"expires_at": timezone.now() - timedelta(seconds=1)},
            {"consumed_at": timezone.now()},
        ],
    )
    def test_invalid_intent_is_rejected_before_cloudinary(
        self, api_client, recruiter, overrides
    ):
        intent = _logo_intent(recruiter, **overrides)
        api_client.force_authenticate(recruiter)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset"
        ) as verify:
            response = api_client.patch(
                "/api/v1/companies/me",
                {
                    "name": "Must not save",
                    "logo_upload_id": str(intent.id),
                },
                format="json",
            )
            assert verify.call_count == 0
        assert response.status_code == 400
        assert "logo_upload_id" in _error_fields(response)
        company = Company.objects.get(owner=recruiter)
        assert company.name == ""
        assert company.logo_public_id == ""

    def test_reused_intent_cannot_attach_twice(self, api_client, recruiter):
        intent = _logo_intent(recruiter)
        asset = _verified_for(intent, format="png")
        api_client.force_authenticate(recruiter)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            return_value=asset,
        ) as verify:
            first = api_client.patch(
                "/api/v1/companies/me",
                {"logo_upload_id": str(intent.id)},
                format="json",
            )
            assert first.status_code == 200
            assert verify.call_count == 1

            second = api_client.patch(
                "/api/v1/companies/me",
                {"name": "Second attempt", "logo_upload_id": str(intent.id)},
                format="json",
            )
            assert verify.call_count == 1
        assert second.status_code == 400
        assert "logo_upload_id" in _error_fields(second)
        company = Company.objects.get(owner=recruiter)
        assert company.logo_public_id == intent.public_id
        assert company.name == ""

    def test_intent_consumed_between_verify_and_lock_rolls_back(
        self, api_client, recruiter
    ):
        intent = _logo_intent(recruiter)
        api_client.force_authenticate(recruiter)

        def verify_and_race(intent_arg):
            UploadIntent.objects.filter(pk=intent_arg.pk).update(
                consumed_at=timezone.now()
            )
            return _verified_for(intent_arg, format="png")

        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            verify_and_race,
        ):
            response = api_client.patch(
                "/api/v1/companies/me",
                {
                    "name": "Should not commit",
                    "logo_upload_id": str(intent.id),
                },
                format="json",
            )
        assert response.status_code == 400
        assert "logo_upload_id" in _error_fields(response)
        company = Company.objects.get(owner=recruiter)
        assert company.name == ""
        assert company.logo_public_id == ""

    @pytest.mark.parametrize(
        "overrides",
        [
            {"public_id": "devscore/company_logo/other/asset"},
            {"resource_type": "raw"},
            {"delivery_type": "authenticated"},
            {"format": "gif"},
            {"bytes": 0},
            {"bytes": 2 * 1024 * 1024 + 1},
            {"created_at": timezone.now() - timedelta(minutes=5)},
            {"created_at": timezone.now() + timedelta(minutes=5)},
        ],
    )
    def test_verification_metadata_mismatch_is_rejected(
        self, api_client, recruiter, overrides
    ):
        intent = _logo_intent(recruiter)
        asset = _verified_for(intent, **{"format": "png", **overrides})
        api_client.force_authenticate(recruiter)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            lambda intent_arg: asset,
        ):
            response = api_client.patch(
                "/api/v1/companies/me",
                {
                    "name": "Must not save",
                    "logo_upload_id": str(intent.id),
                },
                format="json",
            )
        assert response.status_code == 400
        assert "logo_upload_id" in _error_fields(response)
        company = Company.objects.get(owner=recruiter)
        assert company.name == ""
        assert company.logo_public_id == ""
        intent.refresh_from_db()
        assert intent.consumed_at is None

    def test_missing_or_upstream_cloudinary_error_maps_cleanly(
        self, api_client, recruiter
    ):
        intent = _logo_intent(recruiter)
        api_client.force_authenticate(recruiter)

        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            lambda intent_arg: (_ for _ in ()).throw(
                CloudinaryVerificationError("missing")
            ),
        ):
            response = api_client.patch(
                "/api/v1/companies/me",
                {"logo_upload_id": str(intent.id)},
                format="json",
            )
        assert response.status_code == 400
        assert "logo_upload_id" in _error_fields(response)

        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            lambda intent_arg: (_ for _ in ()).throw(CloudinaryServiceError()),
        ):
            response = api_client.patch(
                "/api/v1/companies/me",
                {"logo_upload_id": str(intent.id)},
                format="json",
            )
        assert response.status_code == 502
        assert response.json()["success"] is False
        company = Company.objects.get(owner=recruiter)
        assert company.logo_public_id == ""
        intent.refresh_from_db()
        assert intent.consumed_at is None

    @override_settings(CLOUDINARY_URL="")
    def test_unconfigured_cloudinary_on_get_with_logo_returns_503(
        self, api_client, recruiter
    ):
        intent = _logo_intent(recruiter)
        Company.objects.create(
            owner=recruiter, logo_public_id=intent.public_id
        )
        api_client.force_authenticate(recruiter)
        response = api_client.get("/api/v1/companies/me")
        assert response.status_code == 503
        assert response.json()["success"] is False

    @override_settings(CLOUDINARY_URL="")
    def test_unconfigured_cloudinary_on_logo_attach_rolls_back(
        self, api_client, recruiter
    ):
        intent = _logo_intent(recruiter)
        api_client.force_authenticate(recruiter)
        response = api_client.patch(
            "/api/v1/companies/me",
            {"name": "Must roll back", "logo_upload_id": str(intent.id)},
            format="json",
        )
        assert response.status_code == 503
        company = Company.objects.get(owner=recruiter)
        assert company.name == ""
        assert company.logo_public_id == ""
        intent.refresh_from_db()
        assert intent.consumed_at is None
