from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import cloudinary.api
import pytest
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.companies.models import Company
from apps.core.integrations import cloudinary as cloudinary_adapter
from apps.core.integrations.cloudinary import (
    CloudinaryNotConfigured,
    CloudinaryServiceError,
    CloudinaryVerificationError,
)
from apps.core.models import UploadIntent

pytestmark = pytest.mark.django_db

FAKE_CLOUDINARY_URL = "cloudinary://testkey:testsecret@testcloud"


@pytest.fixture(autouse=True)
def clear_cache(settings):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "devscore-upload-tests",
        }
    }
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def candidate():
    return User.objects.create_user(
        email="candidate@example.com",
        password="StrongPass123!",
        role=User.Role.CANDIDATE,
        is_verified=True,
    )


@pytest.fixture
def recruiter():
    return User.objects.create_user(
        email="recruiter@example.com",
        password="StrongPass123!",
        role=User.Role.RECRUITER,
        is_verified=True,
    )


@pytest.fixture
def demo_candidate():
    return User.objects.create_user(
        email="demo-candidate@example.com",
        password="StrongPass123!",
        role=User.Role.CANDIDATE,
        is_verified=True,
        is_demo=True,
    )


def _payload(**overrides):
    payload = {
        "purpose": "candidate_avatar",
        "filename": "photo.png",
        "content_type": "image/png",
        "size_bytes": 1024,
    }
    payload.update(overrides)
    return payload


def _post_signature(api_client, user, payload):
    api_client.force_authenticate(user)
    return api_client.post("/api/v1/uploads/signature", payload, format="json")


class TestUploadSignatureEndpoint:
    def test_requires_authentication(self, api_client):
        response = api_client.post(
            "/api/v1/uploads/signature", _payload(), format="json"
        )
        assert response.status_code == 401
        assert response.json()["success"] is False

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_candidate_avatar_signature_is_signed_and_stored(
        self, api_client, candidate
    ):
        response = _post_signature(api_client, candidate, _payload())
        assert response.status_code == 201
        body = response.json()
        assert body["success"] is True
        data = body["data"]
        assert set(data) == {"upload_id", "upload_url", "fields", "expires_at"}
        assert data["upload_url"] == (
            "https://api.cloudinary.com/v1_1/testcloud/image/upload"
        )
        fields = data["fields"]
        assert fields["api_key"] == "testkey"
        assert fields["type"] == "upload"
        assert fields["allowed_formats"] == "jpg,jpeg,png,webp"
        assert fields["signature"]
        assert fields["public_id"].startswith(
            f"devscore/candidate_avatar/{candidate.id}/"
        )
        assert "testsecret" not in response.content.decode()
        assert "api_secret" not in fields
        assert "testsecret" not in data["upload_url"]

        intent = UploadIntent.objects.get(pk=data["upload_id"])
        assert intent.user == candidate
        assert intent.purpose == UploadIntent.Purpose.CANDIDATE_AVATAR
        assert intent.public_id == fields["public_id"]
        assert intent.resource_type == UploadIntent.ResourceType.IMAGE
        assert intent.delivery_type == UploadIntent.DeliveryType.UPLOAD
        assert intent.allowed_formats == ["jpg", "jpeg", "png", "webp"]
        assert intent.max_bytes == 2 * 1024 * 1024
        assert intent.original_filename == "photo.png"
        assert intent.consumed_at is None
        assert intent.expires_at > intent.created_at

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_resume_signature_uses_private_raw_authenticated_asset(
        self, api_client, candidate
    ):
        response = _post_signature(
            api_client,
            candidate,
            _payload(
                purpose="candidate_resume",
                filename="resume.pdf",
                content_type="application/pdf",
                size_bytes=3 * 1024 * 1024,
            ),
        )
        assert response.status_code == 201, response.json()
        data = response.json()["data"]
        assert data["upload_url"].endswith("/raw/upload")
        assert data["fields"]["type"] == "authenticated"
        assert data["fields"]["allowed_formats"] == "pdf"
        assert data["fields"]["public_id"].startswith(
            f"devscore/candidate_resume/{candidate.id}/"
        )
        assert data["fields"]["public_id"].endswith(".pdf")
        intent = UploadIntent.objects.get(pk=data["upload_id"])
        assert intent.public_id == data["fields"]["public_id"]
        assert intent.resource_type == UploadIntent.ResourceType.RAW
        assert intent.delivery_type == UploadIntent.DeliveryType.AUTHENTICATED
        assert intent.max_bytes == 5 * 1024 * 1024

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_recruiter_logo_signature(self, api_client, recruiter):
        response = _post_signature(
            api_client,
            recruiter,
            _payload(purpose="company_logo", filename="logo.webp", content_type="image/webp"),
        )
        assert response.status_code == 201, response.json()
        intent = UploadIntent.objects.get(pk=response.json()["data"]["upload_id"])
        assert intent.purpose == UploadIntent.Purpose.COMPANY_LOGO
        assert intent.public_id.startswith(f"devscore/company_logo/{recruiter.id}/")
        assert response.json()["data"]["upload_url"].endswith("/image/upload")

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_purpose_must_match_role(self, api_client, candidate, recruiter):
        response = _post_signature(
            api_client, candidate, _payload(purpose="company_logo")
        )
        assert response.status_code == 400
        assert any(error["field"] == "purpose" for error in response.json()["errors"])

        response = _post_signature(
            api_client,
            recruiter,
            _payload(purpose="candidate_avatar", filename="a.png", content_type="image/png"),
        )
        assert response.status_code == 400
        assert any(error["field"] == "purpose" for error in response.json()["errors"])

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_demo_account_cannot_request_signature(self, api_client, demo_candidate):
        response = _post_signature(api_client, demo_candidate, _payload())
        assert response.status_code == 403
        assert response.json()["success"] is False

    def test_unconfigured_or_invalid_cloudinary_returns_503(
        self, api_client, candidate
    ):
        with override_settings(CLOUDINARY_URL=""):
            response = _post_signature(api_client, candidate, _payload())
            assert response.status_code == 503
            assert response.json()["success"] is False
            assert "configured" in response.json()["message"].lower()

        with override_settings(CLOUDINARY_URL="not-a-cloudinary-url"):
            response = _post_signature(api_client, candidate, _payload())
            assert response.status_code == 503
            assert response.json()["success"] is False

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    @pytest.mark.parametrize(
        "overrides, field",
        [
            ({"size_bytes": 2 * 1024 * 1024 + 1}, "size_bytes"),
            ({"filename": "avatar.svg", "content_type": "image/svg+xml"}, "filename"),
            ({"filename": "avatar.pdf", "content_type": "application/pdf"}, "filename"),
            ({"filename": "avatar.jpg", "content_type": "image/png"}, "content_type"),
            ({"filename": "avatar.png", "content_type": "image/svg+xml"}, "content_type"),
            (
                {
                    "purpose": "candidate_resume",
                    "filename": "resume.png",
                    "content_type": "image/png",
                },
                "filename",
            ),
            (
                {
                    "purpose": "candidate_resume",
                    "filename": "resume.pdf",
                    "content_type": "image/png",
                },
                "content_type",
            ),
            (
                {
                    "purpose": "candidate_resume",
                    "filename": "resume.pdf",
                    "content_type": "application/pdf",
                    "size_bytes": 5 * 1024 * 1024 + 1,
                },
                "size_bytes",
            ),
        ],
    )
    def test_invalid_declaration_is_rejected(
        self, api_client, candidate, overrides, field
    ):
        response = _post_signature(api_client, candidate, _payload(**overrides))
        assert response.status_code == 400
        assert any(error["field"] == field for error in response.json()["errors"])
        assert UploadIntent.objects.count() == 0

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_unknown_field_rejected(self, api_client, candidate):
        response = _post_signature(
            api_client, candidate, _payload(public_id="client/controlled")
        )
        assert response.status_code == 400
        assert any(
            error["field"] == "public_id" for error in response.json()["errors"]
        )

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_signature_is_throttled(self, api_client, candidate):
        for _ in range(20):
            response = _post_signature(api_client, candidate, _payload())
            assert response.status_code == 201
        blocked = _post_signature(api_client, candidate, _payload())
        assert blocked.status_code == 429


class TestUploadIntentModel:
    def test_defaults_and_constraints(self, candidate):
        intent = UploadIntent.objects.create(
            user=candidate,
            purpose=UploadIntent.Purpose.CANDIDATE_AVATAR,
            public_id="devscore/candidate_avatar/x/y",
            max_bytes=100,
            expires_at="2030-01-01T00:00:00Z",
        )
        assert intent.resource_type == UploadIntent.ResourceType.IMAGE
        assert intent.delivery_type == UploadIntent.DeliveryType.UPLOAD
        assert intent.allowed_formats == []
        assert intent.is_consumed is False

        with pytest.raises(DjangoValidationError):
            intent.full_clean()


class TestCompanyModelConstraints:
    def test_defaults_and_soft_delete(self, recruiter):
        company = Company.objects.create(owner=recruiter)
        assert company.credit_balance == 3
        assert company.status == Company.Status.ACTIVE
        assert company.size == ""
        assert company.logo_public_id == ""
        assert company.is_deleted is False

    def test_negative_credit_balance_rejected_by_validation(self, recruiter):
        company = Company(owner=recruiter, credit_balance=-1)
        with pytest.raises(DjangoValidationError):
            company.full_clean()

    def test_negative_credit_balance_rejected_by_database(
        self, recruiter
    ):
        company = Company.objects.create(owner=recruiter)
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Company.objects.filter(pk=company.pk).update(credit_balance=-1)
        company.refresh_from_db()
        assert company.credit_balance == 3


class TestCloudinaryAdapter:
    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_credentials_are_parsed_from_url(self):
        creds = cloudinary_adapter.get_credentials()
        assert creds.cloud_name == "testcloud"
        assert creds.api_key == "testkey"
        assert creds.api_secret == "testsecret"

    @override_settings(CLOUDINARY_URL="cloudinary://api%20key:sec%2Fret@my-cloud")
    def test_credentials_are_url_decoded(self):
        creds = cloudinary_adapter.get_credentials()
        assert creds.cloud_name == "my-cloud"
        assert creds.api_key == "api key"
        assert creds.api_secret == "sec/ret"

    @pytest.mark.parametrize(
        "value",
        [
            "",
            "   ",
            "not-a-cloudinary-url",
            "https://testkey:testsecret@testcloud",
            "cloudinary://testkey:testsecret@",
            "cloudinary://:testsecret@testcloud",
            "cloudinary://testkey:@testcloud",
        ],
    )
    def test_missing_or_invalid_configuration_raises(self, value):
        with override_settings(CLOUDINARY_URL=value):
            with pytest.raises(CloudinaryNotConfigured):
                cloudinary_adapter.get_credentials()

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_sign_upload_returns_only_public_signed_fields(self):
        signed = cloudinary_adapter.sign_upload(
            public_id="devscore/candidate_avatar/u/abc",
            resource_type=UploadIntent.ResourceType.IMAGE,
            delivery_type=UploadIntent.DeliveryType.UPLOAD,
            allowed_formats=("jpg", "jpeg", "png", "webp"),
        )
        assert signed.upload_url == (
            "https://api.cloudinary.com/v1_1/testcloud/image/upload"
        )
        assert set(signed.fields) == {
            "public_id",
            "timestamp",
            "type",
            "allowed_formats",
            "signature",
            "api_key",
        }
        assert signed.fields["public_id"] == "devscore/candidate_avatar/u/abc"
        assert signed.fields["type"] == "upload"
        assert signed.fields["allowed_formats"] == "jpg,jpeg,png,webp"
        assert signed.fields["api_key"] == "testkey"
        assert "testsecret" not in str(signed.fields)
        assert "api_secret" not in signed.fields

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_sign_upload_raw_authenticated(self):
        signed = cloudinary_adapter.sign_upload(
            public_id="devscore/candidate_resume/u/abc.pdf",
            resource_type=UploadIntent.ResourceType.RAW,
            delivery_type=UploadIntent.DeliveryType.AUTHENTICATED,
            allowed_formats=("pdf",),
        )
        assert signed.upload_url == (
            "https://api.cloudinary.com/v1_1/testcloud/raw/upload"
        )
        assert signed.fields["type"] == "authenticated"
        assert signed.fields["allowed_formats"] == "pdf"

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_verify_asset_normalizes_raw_format_from_public_id(self):
        intent = SimpleNamespace(
            public_id="devscore/candidate_resume/u/abc.pdf",
            resource_type="raw",
            delivery_type="authenticated",
        )
        response_payload = {
            "public_id": intent.public_id,
            "resource_type": "raw",
            "type": "authenticated",
            "format": None,
            "bytes": 4096,
            "created_at": "2026-12-20T10:30:00Z",
        }
        with patch(
            "apps.core.integrations.cloudinary.cloudinary.api.resource",
            return_value=response_payload,
        ) as resource:
            asset = cloudinary_adapter.verify_asset(intent)

        resource.assert_called_once_with(
            intent.public_id,
            resource_type="raw",
            type="authenticated",
            cloud_name="testcloud",
            api_key="testkey",
            api_secret="testsecret",
        )
        assert asset.public_id == intent.public_id
        assert asset.format == "pdf"
        assert asset.bytes == 4096
        assert asset.resource_type == "raw"
        assert asset.delivery_type == "authenticated"
        assert asset.created_at == datetime(2026, 12, 20, 10, 30, tzinfo=UTC)

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_verify_asset_uses_explicit_format_when_present(self):
        intent = SimpleNamespace(
            public_id="devscore/candidate_avatar/u/abc",
            resource_type="image",
            delivery_type="upload",
        )
        payload = {
            "public_id": intent.public_id,
            "resource_type": "image",
            "type": "upload",
            "format": "PNG",
            "bytes": 2048,
            "created_at": "2026-12-20T10:30:00Z",
        }
        with patch(
            "apps.core.integrations.cloudinary.cloudinary.api.resource",
            return_value=payload,
        ):
            asset = cloudinary_adapter.verify_asset(intent)
        assert asset.format == "png"

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_verify_asset_missing_raises_verification_error(self):
        intent = SimpleNamespace(
            public_id="devscore/candidate_avatar/u/missing",
            resource_type="image",
            delivery_type="upload",
        )
        with patch(
            "apps.core.integrations.cloudinary.cloudinary.api.resource",
            side_effect=cloudinary.api.NotFound("not found"),
        ):
            with pytest.raises(CloudinaryVerificationError):
                cloudinary_adapter.verify_asset(intent)

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_verify_asset_upstream_failure_raises_service_error(self):
        intent = SimpleNamespace(
            public_id="devscore/candidate_avatar/u/abc",
            resource_type="image",
            delivery_type="upload",
        )
        with patch(
            "apps.core.integrations.cloudinary.cloudinary.api.resource",
            side_effect=RuntimeError("network down"),
        ):
            with pytest.raises(CloudinaryServiceError):
                cloudinary_adapter.verify_asset(intent)

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_verify_asset_rejects_non_mapping_response(self):
        intent = SimpleNamespace(
            public_id="devscore/candidate_avatar/u/abc",
            resource_type="image",
            delivery_type="upload",
        )
        with patch(
            "apps.core.integrations.cloudinary.cloudinary.api.resource",
            return_value=["unexpected"],
        ):
            with pytest.raises(CloudinaryVerificationError):
                cloudinary_adapter.verify_asset(intent)

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_build_image_url_uses_public_cdn_and_transformation(self):
        url = cloudinary_adapter.build_image_url(
            "devscore/candidate_avatar/u/abc",
            {"width": 256, "height": 256, "crop": "fill", "gravity": "face"},
        )
        assert url.startswith(
            "https://res.cloudinary.com/testcloud/image/upload/"
        )
        assert "c_fill" in url
        assert "g_face" in url
        assert "h_256" in url
        assert "w_256" in url
        assert "devscore/candidate_avatar/u/abc" in url
        assert "testsecret" not in url

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_build_signed_resume_url_is_private_and_expiring(self):
        ttl = timedelta(minutes=5)
        before = timezone.now()
        signed = cloudinary_adapter.build_signed_resume_url(
            "devscore/candidate_resume/u/abc.pdf",
            ttl,
        )
        after = timezone.now()

        assert signed.url.startswith(
            "https://api.cloudinary.com/v1_1/testcloud/raw/download?"
        )
        assert "type=authenticated" in signed.url
        assert "format=pdf" in signed.url
        assert "signature=" in signed.url
        assert "expires_at=" in signed.url
        assert "public_id=" in signed.url
        assert "testsecret" not in signed.url
        assert before + ttl - timedelta(seconds=1) <= signed.expires_at
        assert signed.expires_at <= after + ttl

    @override_settings(CLOUDINARY_URL=FAKE_CLOUDINARY_URL)
    def test_destroy_asset_passes_cloudinary_options(self):
        with patch(
            "apps.core.integrations.cloudinary.cloudinary.uploader.destroy",
            return_value={"result": "ok"},
        ) as destroy:
            result = cloudinary_adapter.destroy_asset(
                "devscore/candidate_avatar/u/abc",
                resource_type="image",
                delivery_type="upload",
            )
        destroy.assert_called_once_with(
            "devscore/candidate_avatar/u/abc",
            resource_type="image",
            type="upload",
            invalidate=True,
            cloud_name="testcloud",
            api_key="testkey",
            api_secret="testsecret",
        )
        assert result == {"result": "ok"}

    def test_destroy_asset_requires_configuration(self):
        with override_settings(CLOUDINARY_URL=""):
            with pytest.raises(CloudinaryNotConfigured):
                cloudinary_adapter.destroy_asset(
                    "devscore/candidate_avatar/u/abc",
                    resource_type="image",
                    delivery_type="upload",
                )

    def test_build_image_url_requires_configuration(self):
        with override_settings(CLOUDINARY_URL=""):
            with pytest.raises(CloudinaryNotConfigured):
                cloudinary_adapter.build_image_url(
                    "devscore/candidate_avatar/u/abc", {"width": 256}
                )

    def test_build_signed_resume_url_requires_configuration(self):
        with override_settings(CLOUDINARY_URL=""):
            with pytest.raises(CloudinaryNotConfigured):
                cloudinary_adapter.build_signed_resume_url(
                    "devscore/candidate_resume/u/abc.pdf", timedelta(minutes=5)
                )
