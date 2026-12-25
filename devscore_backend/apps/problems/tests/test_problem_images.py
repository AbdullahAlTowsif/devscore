from __future__ import annotations

import uuid
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.test import override_settings
from django.utils import timezone

from apps.core.integrations.cloudinary import (
    CloudinaryServiceError,
    CloudinaryVerificationError,
    VerifiedAsset,
)
from apps.core.models import UploadIntent
from apps.problems.models import Problem

from .conftest import coding_payload, error_fields, mcq_payload

pytestmark = pytest.mark.django_db


def _problem_image_intent(user, **overrides):
    defaults = {
        "purpose": UploadIntent.Purpose.PROBLEM_IMAGE,
        "public_id": f"devscore/problem_image/{user.id}/{uuid.uuid4().hex}",
        "resource_type": UploadIntent.ResourceType.IMAGE,
        "delivery_type": UploadIntent.DeliveryType.UPLOAD,
        "allowed_formats": ["jpg", "jpeg", "png", "webp"],
        "max_bytes": 2 * 1024 * 1024,
        "original_filename": "diagram.png",
        "expires_at": timezone.now() + timedelta(minutes=10),
    }
    defaults.update(overrides)
    return UploadIntent.objects.create(user=user, **defaults)


def _verified_asset(intent, *, format="png", bytes=2048):
    return VerifiedAsset(
        public_id=intent.public_id,
        format=format,
        bytes=bytes,
        resource_type=intent.resource_type,
        delivery_type=intent.delivery_type,
        created_at=timezone.now(),
    )


def _create_problem(api_client, user, payload=None):
    api_client.force_authenticate(user)
    response = api_client.post(
        "/api/v1/problems", payload or coding_payload(), format="json"
    )
    assert response.status_code == 201, response.json()
    return response.json()["data"]


class TestProblemImageUploadSignature:
    def test_recruiter_can_request_problem_image_signature(
        self, api_client, recruiter
    ):
        api_client.force_authenticate(recruiter)
        response = api_client.post(
            "/api/v1/uploads/signature",
            {
                "purpose": "problem_image",
                "filename": "diagram.png",
                "content_type": "image/png",
                "size_bytes": 1024,
            },
            format="json",
        )
        assert response.status_code == 201, response.json()
        data = response.json()["data"]
        intent = UploadIntent.objects.get(pk=data["upload_id"])
        assert intent.user == recruiter
        assert intent.purpose == UploadIntent.Purpose.PROBLEM_IMAGE
        assert intent.resource_type == UploadIntent.ResourceType.IMAGE
        assert intent.delivery_type == UploadIntent.DeliveryType.UPLOAD
        assert intent.allowed_formats == ["jpg", "jpeg", "png", "webp"]
        assert intent.max_bytes == 2 * 1024 * 1024
        assert intent.public_id.startswith(
            f"devscore/problem_image/{recruiter.id}/"
        )
        assert data["upload_url"].endswith("/image/upload")
        assert data["fields"]["type"] == "upload"

    def test_candidate_cannot_request_problem_image(self, api_client, candidate):
        api_client.force_authenticate(candidate)
        response = api_client.post(
            "/api/v1/uploads/signature",
            {
                "purpose": "problem_image",
                "filename": "diagram.png",
                "content_type": "image/png",
                "size_bytes": 1024,
            },
            format="json",
        )
        assert response.status_code == 400
        assert "purpose" in error_fields(response)
        assert UploadIntent.objects.count() == 0

    def test_demo_recruiter_cannot_request_problem_image(
        self, api_client, demo_recruiter
    ):
        api_client.force_authenticate(demo_recruiter)
        response = api_client.post(
            "/api/v1/uploads/signature",
            {
                "purpose": "problem_image",
                "filename": "diagram.png",
                "content_type": "image/png",
                "size_bytes": 1024,
            },
            format="json",
        )
        assert response.status_code == 403
        assert UploadIntent.objects.count() == 0

    @pytest.mark.parametrize(
        "overrides, field",
        [
            ({"filename": "diagram.gif", "content_type": "image/gif"}, "filename"),
            ({"filename": "diagram.pdf", "content_type": "application/pdf"}, "filename"),
            ({"filename": "diagram.png", "content_type": "image/jpeg"}, "content_type"),
            ({"size_bytes": 2 * 1024 * 1024 + 1}, "size_bytes"),
            ({"size_bytes": 0}, "size_bytes"),
        ],
    )
    def test_invalid_problem_image_declaration(
        self, api_client, recruiter, overrides, field
    ):
        payload = {
            "purpose": "problem_image",
            "filename": "diagram.png",
            "content_type": "image/png",
            "size_bytes": 1024,
        }
        payload.update(overrides)
        api_client.force_authenticate(recruiter)
        response = api_client.post(
            "/api/v1/uploads/signature", payload, format="json"
        )
        assert response.status_code == 400, response.json()
        assert field in error_fields(response)
        assert UploadIntent.objects.count() == 0


class TestProblemImageAttach:
    def test_create_problem_with_verified_images(self, api_client, recruiter):
        first = _problem_image_intent(recruiter)
        second = _problem_image_intent(recruiter)
        assets = {
            first.public_id: _verified_asset(first),
            second.public_id: _verified_asset(second, format="jpg"),
        }
        payload = coding_payload(
            image_upload_ids=[str(first.id), str(second.id)]
        )
        api_client.force_authenticate(recruiter)

        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            side_effect=lambda intent: assets[intent.public_id],
        ) as verify:
            response = api_client.post(
                "/api/v1/problems", payload, format="json"
            )

        assert response.status_code == 201, response.json()
        assert verify.call_count == 2
        data = response.json()["data"]
        images = data["images"]
        assert len(images) == 2
        assert all(set(image) == {"url"} for image in images)
        assert all(
            image["url"].startswith(
                "https://res.cloudinary.com/testcloud/image/upload/"
            )
            for image in images
        )
        assert "statement_images" not in data
        assert "image_upload_ids" not in data
        assert all("public_id" not in image for image in images)

        problem = Problem.objects.get(pk=data["id"])
        assert problem.statement_images == [first.public_id, second.public_id]
        first.refresh_from_db()
        second.refresh_from_db()
        assert first.consumed_at is not None
        assert second.consumed_at is not None

    def test_attach_rejects_foreign_wrong_purpose_expired_and_consumed_intents(
        self, api_client, recruiter, other_recruiter
    ):
        foreign = _problem_image_intent(other_recruiter)
        wrong_purpose = _problem_image_intent(
            recruiter, purpose=UploadIntent.Purpose.COMPANY_LOGO
        )
        expired = _problem_image_intent(
            recruiter, expires_at=timezone.now() - timedelta(seconds=1)
        )
        consumed = _problem_image_intent(
            recruiter, consumed_at=timezone.now()
        )
        for intent in (foreign, wrong_purpose, expired, consumed):
            api_client.force_authenticate(recruiter)
            with patch(
                "apps.core.integrations.cloudinary.verify_asset"
            ) as verify:
                response = api_client.post(
                    "/api/v1/problems",
                    coding_payload(image_upload_ids=[str(intent.id)]),
                    format="json",
                )
                assert verify.call_count == 0
            assert response.status_code == 400
            assert "image_upload_ids" in error_fields(response)
            assert Problem.objects.count() == 0
            intent.refresh_from_db()
            assert intent.consumed_at is None or intent is consumed

    def test_attach_rejects_duplicate_unknown_and_too_many_upload_ids(
        self, api_client, recruiter
    ):
        intent = _problem_image_intent(recruiter)
        api_client.force_authenticate(recruiter)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset"
        ) as verify:
            duplicate = api_client.post(
                "/api/v1/problems",
                coding_payload(
                    image_upload_ids=[str(intent.id), str(intent.id)]
                ),
                format="json",
            )
            unknown = api_client.post(
                "/api/v1/problems",
                coding_payload(image_upload_ids=[str(uuid.uuid4())]),
                format="json",
            )
            too_many = api_client.post(
                "/api/v1/problems",
                coding_payload(
                    image_upload_ids=[
                        str(uuid.uuid4()) for _ in range(6)
                    ]
                ),
                format="json",
            )
            assert verify.call_count == 0
        for response in (duplicate, unknown, too_many):
            assert response.status_code == 400, response.json()
            assert "image_upload_ids" in error_fields(response)
        assert Problem.objects.count() == 0
        intent.refresh_from_db()
        assert intent.consumed_at is None

    def test_verification_failure_rolls_back(self, api_client, recruiter):
        intent = _problem_image_intent(recruiter)
        api_client.force_authenticate(recruiter)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            side_effect=CloudinaryVerificationError("missing"),
        ):
            response = api_client.post(
                "/api/v1/problems",
                coding_payload(image_upload_ids=[str(intent.id)]),
                format="json",
            )
        assert response.status_code == 400
        assert "image_upload_ids" in error_fields(response)
        assert Problem.objects.count() == 0
        intent.refresh_from_db()
        assert intent.consumed_at is None

    def test_metadata_mismatch_is_rejected(self, api_client, recruiter):
        intent = _problem_image_intent(recruiter)
        asset = _verified_asset(intent, format="gif")
        api_client.force_authenticate(recruiter)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            return_value=asset,
        ):
            response = api_client.post(
                "/api/v1/problems",
                coding_payload(image_upload_ids=[str(intent.id)]),
                format="json",
            )
        assert response.status_code == 400
        assert "image_upload_ids" in error_fields(response)
        assert Problem.objects.count() == 0
        intent.refresh_from_db()
        assert intent.consumed_at is None

    def test_upstream_cloudinary_failure_returns_502(
        self, api_client, recruiter
    ):
        intent = _problem_image_intent(recruiter)
        api_client.force_authenticate(recruiter)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            side_effect=CloudinaryServiceError(),
        ):
            response = api_client.post(
                "/api/v1/problems",
                coding_payload(image_upload_ids=[str(intent.id)]),
                format="json",
            )
        assert response.status_code == 502
        assert Problem.objects.count() == 0
        intent.refresh_from_db()
        assert intent.consumed_at is None

    @override_settings(CLOUDINARY_URL="")
    def test_unconfigured_cloudinary_returns_503(
        self, api_client, recruiter
    ):
        intent = _problem_image_intent(recruiter)
        api_client.force_authenticate(recruiter)
        response = api_client.post(
            "/api/v1/problems",
            coding_payload(image_upload_ids=[str(intent.id)]),
            format="json",
        )
        assert response.status_code == 503
        assert response.json()["success"] is False
        assert Problem.objects.count() == 0
        intent.refresh_from_db()
        assert intent.consumed_at is None

    def test_images_allowed_on_non_coding_problems(self, api_client, recruiter):
        intent = _problem_image_intent(recruiter)
        api_client.force_authenticate(recruiter)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            return_value=_verified_asset(intent),
        ):
            response = api_client.post(
                "/api/v1/problems",
                mcq_payload(image_upload_ids=[str(intent.id)]),
                format="json",
            )
        assert response.status_code == 201, response.json()
        assert len(response.json()["data"]["images"]) == 1


class TestProblemImageUpdate:
    def _problem_with_image(self, api_client, recruiter):
        intent = _problem_image_intent(recruiter)
        api_client.force_authenticate(recruiter)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            return_value=_verified_asset(intent),
        ):
            problem = _create_problem(
                api_client,
                recruiter,
                coding_payload(image_upload_ids=[str(intent.id)]),
            )
        assert len(problem["images"]) == 1
        return problem, intent

    def test_replacing_images_cleans_up_old_asset_after_commit(
        self, api_client, recruiter, django_capture_on_commit_callbacks
    ):
        problem, old_intent = self._problem_with_image(api_client, recruiter)
        new_intent = _problem_image_intent(recruiter)
        destroyed = []
        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            return_value=_verified_asset(new_intent),
        ), patch(
            "apps.core.integrations.cloudinary.destroy_asset",
            lambda public_id, **kwargs: destroyed.append((public_id, kwargs)),
        ):
            with django_capture_on_commit_callbacks(execute=True):
                response = api_client.patch(
                    f"/api/v1/problems/{problem['id']}",
                    {"image_upload_ids": [str(new_intent.id)]},
                    format="json",
                )
        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert len(data["images"]) == 1
        assert set(data["images"][0]) == {"url"}
        assert destroyed == [
            (
                old_intent.public_id,
                {"resource_type": "image", "delivery_type": "upload"},
            )
        ]
        stored = Problem.objects.get(pk=problem["id"])
        assert stored.statement_images == [new_intent.public_id]
        new_intent.refresh_from_db()
        assert new_intent.consumed_at is not None

    def test_clearing_images_with_empty_list_cleans_up(
        self, api_client, recruiter, django_capture_on_commit_callbacks
    ):
        problem, old_intent = self._problem_with_image(api_client, recruiter)
        destroyed = []
        with patch(
            "apps.core.integrations.cloudinary.destroy_asset",
            lambda public_id, **kwargs: destroyed.append(public_id),
        ):
            with django_capture_on_commit_callbacks(execute=True):
                response = api_client.patch(
                    f"/api/v1/problems/{problem['id']}",
                    {"image_upload_ids": []},
                    format="json",
                )
        assert response.status_code == 200, response.json()
        assert response.json()["data"]["images"] == []
        assert destroyed == [old_intent.public_id]
        assert Problem.objects.get(pk=problem["id"]).statement_images == []

    def test_omitting_image_upload_ids_keeps_existing_images(
        self, api_client, recruiter, django_capture_on_commit_callbacks
    ):
        problem, old_intent = self._problem_with_image(api_client, recruiter)
        destroyed = []
        with patch(
            "apps.core.integrations.cloudinary.destroy_asset",
            lambda public_id, **kwargs: destroyed.append(public_id),
        ):
            with django_capture_on_commit_callbacks(execute=True):
                response = api_client.patch(
                    f"/api/v1/problems/{problem['id']}",
                    {"title": "Retitled"},
                    format="json",
                )
        assert response.status_code == 200, response.json()
        assert len(response.json()["data"]["images"]) == 1
        assert destroyed == []
        assert Problem.objects.get(pk=problem["id"]).statement_images == [
            old_intent.public_id
        ]

    def test_invalid_image_upload_leaves_existing_images(
        self, api_client, recruiter, django_capture_on_commit_callbacks
    ):
        problem, old_intent = self._problem_with_image(api_client, recruiter)
        bad_intent = _problem_image_intent(
            recruiter,
            purpose=UploadIntent.Purpose.COMPANY_LOGO,
        )
        destroyed = []
        with patch(
            "apps.core.integrations.cloudinary.destroy_asset",
            lambda public_id, **kwargs: destroyed.append(public_id),
        ):
            with django_capture_on_commit_callbacks(execute=True):
                response = api_client.patch(
                    f"/api/v1/problems/{problem['id']}",
                    {"image_upload_ids": [str(bad_intent.id)]},
                    format="json",
                )
        assert response.status_code == 400
        assert "image_upload_ids" in error_fields(response)
        assert destroyed == []
        stored = Problem.objects.get(pk=problem["id"])
        assert stored.statement_images == [old_intent.public_id]
        bad_intent.refresh_from_db()
        assert bad_intent.consumed_at is None
