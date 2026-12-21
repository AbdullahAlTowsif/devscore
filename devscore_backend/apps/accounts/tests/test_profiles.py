from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from unittest.mock import patch

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import CandidateProfile, User
from apps.accounts.services import register_user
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
            "LOCATION": "devscore-profile-tests",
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
def candidate():
    return User.objects.create_user(
        email="candidate@example.com",
        password="StrongPass123!",
        role=User.Role.CANDIDATE,
        is_verified=True,
    )


@pytest.fixture
def other_candidate():
    return User.objects.create_user(
        email="other-candidate@example.com",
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
def admin():
    return User.objects.create_user(
        email="admin@example.com",
        password="StrongPass123!",
        role=User.Role.ADMIN,
        is_verified=True,
        is_staff=True,
        is_superuser=True,
    )


def _make_intent(
    user,
    purpose,
    *,
    resource_type,
    delivery_type,
    allowed_formats,
    max_bytes=2 * 1024 * 1024,
    original_filename="file.png",
    expires_at=None,
    consumed_at=None,
):
    suffix = ".pdf" if resource_type == UploadIntent.ResourceType.RAW else ""
    if purpose == UploadIntent.Purpose.CANDIDATE_RESUME:
        suffix = ".pdf"
    public_id = f"devscore/{purpose}/{user.id}/{uuid.uuid4().hex}{suffix}"
    return UploadIntent.objects.create(
        user=user,
        purpose=purpose,
        public_id=public_id,
        resource_type=resource_type,
        delivery_type=delivery_type,
        allowed_formats=list(allowed_formats),
        max_bytes=max_bytes,
        original_filename=original_filename,
        expires_at=expires_at or timezone.now() + timedelta(minutes=10),
        consumed_at=consumed_at,
    )


def _avatar_intent(user, **overrides):
    defaults = {
        "resource_type": UploadIntent.ResourceType.IMAGE,
        "delivery_type": UploadIntent.DeliveryType.UPLOAD,
        "allowed_formats": ["jpg", "jpeg", "png", "webp"],
        "original_filename": "avatar.png",
    }
    defaults.update(overrides)
    return _make_intent(
        user, UploadIntent.Purpose.CANDIDATE_AVATAR, **defaults
    )


def _resume_intent(user, **overrides):
    defaults = {
        "resource_type": UploadIntent.ResourceType.RAW,
        "delivery_type": UploadIntent.DeliveryType.AUTHENTICATED,
        "allowed_formats": ["pdf"],
        "max_bytes": 5 * 1024 * 1024,
        "original_filename": "resume.pdf",
    }
    defaults.update(overrides)
    return _make_intent(
        user, UploadIntent.Purpose.CANDIDATE_RESUME, **defaults
    )


def _verified_for(intent, *, format=None, bytes=1024, **overrides):
    payload = {
        "public_id": intent.public_id,
        "format": format or intent.allowed_formats[0],
        "bytes": bytes,
        "resource_type": intent.resource_type,
        "delivery_type": intent.delivery_type,
        "created_at": timezone.now(),
    }
    payload.update(overrides)
    return VerifiedAsset(**payload)


def _error_fields(response):
    return {error["field"] for error in response.json()["errors"]}


class TestProfileLifecycle:
    def test_candidate_profile_defaults(self, candidate):
        profile = CandidateProfile.objects.create(user=candidate)
        assert profile.headline == ""
        assert profile.bio == ""
        assert profile.skills == []
        assert profile.experience == []
        assert profile.links == []
        assert profile.avatar_public_id == ""
        assert profile.resume_public_id == ""
        assert profile.resume_bytes is None
        assert profile.resume_uploaded_at is None

    def test_register_candidate_creates_profile_in_same_transaction(self):
        user = register_user(
            email="new-candidate@example.com",
            password="StrongPass123!",
            role=User.Role.CANDIDATE,
            first_name="New",
            last_name="Candidate",
        )
        assert CandidateProfile.objects.filter(user=user).count() == 1

    def test_register_recruiter_creates_company_with_three_credits(self):
        user = register_user(
            email="new-recruiter@example.com",
            password="StrongPass123!",
            role=User.Role.RECRUITER,
        )
        company = Company.objects.get(owner=user)
        assert company.credit_balance == 3
        assert company.status == Company.Status.ACTIVE

    def test_google_signup_creates_matching_profile_and_company(
        self, api_client, monkeypatch
    ):
        claims = [
            {
                "sub": "google-candidate-sub",
                "email": "google.candidate@example.com",
                "email_verified": True,
                "given_name": "Google",
                "family_name": "Candidate",
            },
            {
                "sub": "google-recruiter-sub",
                "email": "google.recruiter@example.com",
                "email_verified": True,
                "given_name": "Google",
                "family_name": "Recruiter",
            },
        ]

        monkeypatch.setattr(
            "apps.accounts.services.verify_google_id_token",
            lambda token: dict(claims[int(token)]),
        )

        candidate_response = api_client.post(
            "/api/v1/auth/google",
            {"id_token": "0", "role": "candidate"},
            format="json",
        )
        recruiter_response = api_client.post(
            "/api/v1/auth/google",
            {"id_token": "1", "role": "recruiter"},
            format="json",
        )
        assert candidate_response.status_code == 200
        assert recruiter_response.status_code == 200

        google_candidate = User.objects.get(email="google.candidate@example.com")
        google_recruiter = User.objects.get(email="google.recruiter@example.com")
        assert CandidateProfile.objects.filter(user=google_candidate).exists()
        company = Company.objects.get(owner=google_recruiter)
        assert company.credit_balance == 3

        repeat = api_client.post(
            "/api/v1/auth/google",
            {"id_token": "0", "role": "candidate"},
            format="json",
        )
        assert repeat.status_code == 200
        assert User.objects.filter(email="google.candidate@example.com").count() == 1
        assert CandidateProfile.objects.filter(user=google_candidate).count() == 1

    def test_legacy_candidate_profile_is_created_idempotently(
        self, api_client, candidate
    ):
        assert not CandidateProfile.objects.filter(user=candidate).exists()
        api_client.force_authenticate(candidate)

        first = api_client.get("/api/v1/candidates/me")
        second = api_client.get("/api/v1/candidates/me")

        assert first.status_code == 200
        assert second.status_code == 200
        assert CandidateProfile.objects.filter(user=candidate).count() == 1

    def test_legacy_company_is_created_once_without_regranting_credits(
        self, api_client, recruiter
    ):
        assert not Company.objects.filter(owner=recruiter).exists()
        api_client.force_authenticate(recruiter)

        first = api_client.get("/api/v1/companies/me")
        assert first.status_code == 200
        company = Company.objects.get(owner=recruiter)
        assert company.credit_balance == 3

        Company.objects.filter(pk=company.pk).update(credit_balance=1)
        second = api_client.get("/api/v1/companies/me")
        assert second.status_code == 200
        company.refresh_from_db()
        assert company.credit_balance == 1
        assert Company.objects.filter(owner=recruiter).count() == 1

    def test_demo_seed_is_idempotent_and_populates_profiles(self):
        call_command("seed_demo_users")
        call_command("seed_demo_users")

        demo_candidate = User.objects.get(email="candidate@demo.devscore.test")
        demo_recruiter = User.objects.get(email="recruiter@demo.devscore.test")
        assert demo_candidate.is_demo is True
        assert demo_recruiter.is_demo is True

        profile = CandidateProfile.objects.get(user=demo_candidate)
        assert profile.headline
        assert profile.skills
        assert CandidateProfile.objects.filter(user=demo_candidate).count() == 1

        company = Company.objects.get(owner=demo_recruiter)
        assert company.name
        assert company.credit_balance == 3
        assert Company.objects.filter(owner=demo_recruiter).count() == 1


class TestCandidateProfilePermissions:
    def test_requires_authentication(self, api_client):
        for method, path in [
            ("get", "/api/v1/candidates/me"),
            ("patch", "/api/v1/candidates/me"),
            ("get", "/api/v1/companies/me"),
            ("patch", "/api/v1/companies/me"),
        ]:
            response = getattr(api_client, method)(
                path, {}, format="json"
            ) if method == "patch" else getattr(api_client, method)(path)
            assert response.status_code == 401
            assert response.json()["success"] is False

    def test_recruiter_and_admin_cannot_access_candidate_profile(
        self, api_client, recruiter, admin
    ):
        for user in (recruiter, admin):
            api_client.force_authenticate(user)
            assert api_client.get("/api/v1/candidates/me").status_code == 403
            response = api_client.patch(
                "/api/v1/candidates/me", {"headline": "Nope"}, format="json"
            )
            assert response.status_code == 403

    def test_candidate_and_admin_cannot_access_company_profile(
        self, api_client, candidate, admin
    ):
        for user in (candidate, admin):
            api_client.force_authenticate(user)
            assert api_client.get("/api/v1/companies/me").status_code == 403
            assert (
                api_client.patch(
                    "/api/v1/companies/me", {"name": "Nope"}, format="json"
                ).status_code
                == 403
            )

    def test_demo_candidate_can_read_but_not_mutate_profile(
        self, api_client, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            call_command("seed_demo_users")
        demo = User.objects.get(email="candidate@demo.devscore.test")
        api_client.force_authenticate(demo)

        read = api_client.get("/api/v1/candidates/me")
        assert read.status_code == 200
        assert read.json()["data"]["headline"]

        write = api_client.patch(
            "/api/v1/candidates/me", {"headline": "Hacked"}, format="json"
        )
        assert write.status_code == 403
        profile = CandidateProfile.objects.get(user=demo)
        assert profile.headline != "Hacked"

    def test_demo_recruiter_can_read_but_not_mutate_company(self, api_client):
        call_command("seed_demo_users")
        demo = User.objects.get(email="recruiter@demo.devscore.test")
        api_client.force_authenticate(demo)

        read = api_client.get("/api/v1/companies/me")
        assert read.status_code == 200
        assert read.json()["data"]["credit_balance"] == 3

        write = api_client.patch(
            "/api/v1/companies/me", {"name": "Hacked"}, format="json"
        )
        assert write.status_code == 403
        company = Company.objects.get(owner=demo)
        assert company.name != "Hacked"


class TestCandidateProfileEndpoint:
    def test_get_returns_shape_and_no_store(self, api_client, candidate):
        api_client.force_authenticate(candidate)
        response = api_client.get("/api/v1/candidates/me")

        assert response.status_code == 200
        assert response["Cache-Control"] == "no-store"
        body = response.json()
        assert body["success"] is True
        data = body["data"]
        assert set(data) == {
            "headline",
            "bio",
            "skills",
            "experience",
            "links",
            "avatar",
            "resume",
            "updated_at",
        }
        assert data["avatar"] is None
        assert data["resume"] is None
        assert data["skills"] == []
        assert data["experience"] == []
        assert data["links"] == []

    def test_patch_updates_and_normalizes_profile_fields(self, api_client, candidate):
        api_client.force_authenticate(candidate)
        payload = {
            "headline": "  Backend developer  ",
            "bio": "Builds APIs.\nLikes tests.",
            "skills": [" Python ", "django", "python", "Django REST"],
            "experience": [
                {
                    "company": " Acme ",
                    "title": " Backend Developer ",
                    "start_date": "2023-01",
                    "end_date": None,
                    "current": True,
                    "description": "  Built services.  ",
                },
                {
                    "company": "Old Co",
                    "title": "Intern",
                    "start_date": "2021-06",
                    "end_date": "2021-12",
                    "current": False,
                },
            ],
            "links": [
                {
                    "label": " GitHub ",
                    "url": "https://github.com/example",
                }
            ],
        }
        response = api_client.patch("/api/v1/candidates/me", payload, format="json")

        assert response.status_code == 200, response.json()
        assert response["Cache-Control"] == "no-store"
        data = response.json()["data"]
        assert data["headline"] == "Backend developer"
        assert data["bio"] == "Builds APIs.\nLikes tests."
        assert data["skills"] == ["Python", "django", "Django REST"]
        assert data["experience"][0] == {
            "company": "Acme",
            "title": "Backend Developer",
            "start_date": "2023-01",
            "end_date": None,
            "current": True,
            "description": "Built services.",
        }
        assert data["experience"][1]["end_date"] == "2021-12"
        assert data["experience"][1]["description"] == ""
        assert data["links"] == [
            {"label": "GitHub", "url": "https://github.com/example"}
        ]

        profile = CandidateProfile.objects.get(user=candidate)
        assert profile.headline == "Backend developer"
        assert profile.skills == ["Python", "django", "Django REST"]
        assert profile.experience == data["experience"]
        assert profile.links == data["links"]

    def test_partial_patch_leaves_other_fields_unchanged(self, api_client, candidate):
        CandidateProfile.objects.create(
            user=candidate,
            headline="Original",
            skills=["Python"],
        )
        api_client.force_authenticate(candidate)
        response = api_client.patch(
            "/api/v1/candidates/me", {"bio": "Updated bio"}, format="json"
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["bio"] == "Updated bio"
        assert data["headline"] == "Original"
        assert data["skills"] == ["Python"]

    @pytest.mark.parametrize(
        "payload, field",
        [
            ({"headline": "x" * 161}, "headline"),
            ({"bio": "x" * 2001}, "bio"),
            ({"skills": ["x"] * 31}, "skills"),
            ({"skills": ["x" * 51]}, "skills"),
            ({"skills": ["   "]}, "skills"),
            ({"skills": [123]}, "skills"),
            ({"skills": "Python"}, "skills"),
            ({"experience": ["not-an-object"]}, "experience"),
            (
                {
                    "experience": [
                        {
                            "company": "A",
                            "title": "B",
                            "start_date": "2023-01",
                            "current": True,
                        }
                    ]
                    * 21
                },
                "experience",
            ),
            (
                {
                    "experience": [
                        {
                            "company": "A",
                            "title": "B" * 121,
                            "start_date": "2023-01",
                            "current": True,
                        }
                    ]
                },
                "experience",
            ),
            (
                {
                    "experience": [
                        {
                            "company": "A",
                            "title": "B",
                            "start_date": "2023-13",
                            "current": True,
                        }
                    ]
                },
                "experience",
            ),
            (
                {
                    "experience": [
                        {
                            "company": "A",
                            "title": "B",
                            "start_date": "2023/01",
                            "current": True,
                        }
                    ]
                },
                "experience",
            ),
            (
                {
                    "experience": [
                        {
                            "company": "A",
                            "title": "B",
                            "start_date": "2023-05",
                            "end_date": "2023-04",
                            "current": False,
                        }
                    ]
                },
                "experience",
            ),
            (
                {
                    "experience": [
                        {
                            "company": "A",
                            "title": "B",
                            "start_date": "2023-05",
                            "end_date": "2023-06",
                            "current": True,
                        }
                    ]
                },
                "experience",
            ),
            (
                {
                    "experience": [
                        {
                            "company": "A",
                            "title": "B",
                            "start_date": "2023-05",
                            "end_date": None,
                            "current": False,
                        }
                    ]
                },
                "experience",
            ),
            (
                {
                    "experience": [
                        {
                            "company": "A",
                            "title": "B",
                            "start_date": "2023-05",
                            "current": "yes",
                        }
                    ]
                },
                "experience",
            ),
            (
                {
                    "experience": [
                        {
                            "company": "A",
                            "title": "B",
                            "start_date": "2023-05",
                            "current": True,
                            "unexpected": "x",
                        }
                    ]
                },
                "experience",
            ),
            (
                {
                    "experience": [
                        {
                            "company": "A",
                            "title": "B",
                            "start_date": "2023-05",
                            "current": True,
                            "description": "x" * 1001,
                        }
                    ]
                },
                "experience",
            ),
            ({"links": ["https://example.com"]}, "links"),
            ({"links": [{"label": "Site", "url": "https://example.com"}] * 11}, "links"),
            ({"links": [{"label": "x" * 51, "url": "https://example.com"}]}, "links"),
            ({"links": [{"label": "Site", "url": f"https://example.com/{'x' * 500}"}]}, "links"),
            ({"links": [{"label": "Site", "url": "javascript:alert(1)"}]}, "links"),
            ({"links": [{"label": "Site", "url": "ftp://example.com"}]}, "links"),
            ({"links": [{"label": "Site", "url": "not a url"}]}, "links"),
            ({"links": [{"label": "Site"}]}, "links"),
            ({"links": [{"label": "Site", "url": "https://example.com", "extra": 1}]}, "links"),
        ],
    )
    def test_invalid_profile_fields_are_rejected(
        self, api_client, candidate, payload, field
    ):
        CandidateProfile.objects.create(
            user=candidate, headline="Original", skills=["Python"]
        )
        api_client.force_authenticate(candidate)
        response = api_client.patch("/api/v1/candidates/me", payload, format="json")
        assert response.status_code == 400
        assert response.json()["success"] is False
        assert field in _error_fields(response)
        profile = CandidateProfile.objects.get(user=candidate)
        assert profile.headline == "Original"
        assert profile.skills == ["Python"]

    @pytest.mark.parametrize(
        "payload, field",
        [
            ({"avatar_public_id": "client/id"}, "avatar_public_id"),
            ({"resume_public_id": "client/id"}, "resume_public_id"),
            ({"resume_filename": "x.pdf"}, "resume_filename"),
            ({"user": "someone"}, "user"),
            ({"avatar": {"url": "https://example.com/a.png"}}, "avatar"),
            ({"unknown": "value"}, "unknown"),
        ],
    )
    def test_unknown_or_protected_fields_are_rejected(
        self, api_client, candidate, payload, field
    ):
        api_client.force_authenticate(candidate)
        response = api_client.patch("/api/v1/candidates/me", payload, format="json")
        assert response.status_code == 400
        assert field in _error_fields(response)

    def test_avatar_upload_is_verified_attached_and_consumed(
        self, api_client, candidate
    ):
        intent = _avatar_intent(candidate)
        asset = _verified_for(intent, format="png", bytes=2048)
        api_client.force_authenticate(candidate)

        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            return_value=asset,
        ) as verify:
            response = api_client.patch(
                "/api/v1/candidates/me",
                {
                    "headline": "With avatar",
                    "avatar_upload_id": str(intent.id),
                },
                format="json",
            )
            assert verify.call_count == 1

        assert response.status_code == 200, response.json()
        assert response["Cache-Control"] == "no-store"
        data = response.json()["data"]
        assert data["avatar"]["url"].startswith(
            "https://res.cloudinary.com/testcloud/image/upload/"
        )
        assert "avatar_public_id" not in data
        assert "avatar_upload_id" not in data
        assert "testsecret" not in response.content.decode()

        intent.refresh_from_db()
        profile = CandidateProfile.objects.get(user=candidate)
        assert intent.consumed_at is not None
        assert profile.avatar_public_id == intent.public_id
        assert profile.headline == "With avatar"

    def test_resume_upload_is_verified_private_and_returns_signed_url(
        self, api_client, candidate
    ):
        intent = _resume_intent(candidate, original_filename="Jane_Doe_Resume.pdf")
        asset = _verified_for(intent, format="pdf", bytes=4096)
        api_client.force_authenticate(candidate)
        now = timezone.now()

        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            lambda intent_arg: asset,
        ):
            response = api_client.patch(
                "/api/v1/candidates/me",
                {"resume_upload_id": str(intent.id)},
                format="json",
            )

        assert response.status_code == 200, response.json()
        assert response["Cache-Control"] == "no-store"
        data = response.json()["data"]
        resume = data["resume"]
        assert resume["filename"] == "Jane_Doe_Resume.pdf"
        assert resume["bytes"] == 4096
        assert resume["url"].startswith(
            "https://api.cloudinary.com/v1_1/testcloud/raw/download?"
        )
        assert "type=authenticated" in resume["url"]
        assert "format=pdf" in resume["url"]
        assert "signature=" in resume["url"]
        assert "expires_at=" in resume["url"]
        assert "testsecret" not in response.content.decode()
        assert "resume_public_id" not in data
        assert "resume_upload_id" not in data
        expires_at = datetime.fromisoformat(
            resume["expires_at"].replace("Z", "+00:00")
        )
        assert expires_at > now

        intent.refresh_from_db()
        assert intent.consumed_at is not None
        profile = CandidateProfile.objects.get(user=candidate)
        assert profile.resume_public_id == intent.public_id
        assert profile.resume_bytes == 4096
        assert profile.resume_filename == "Jane_Doe_Resume.pdf"
        assert profile.resume_uploaded_at is not None

    def test_avatar_and_resume_can_be_attached_in_one_patch(
        self, api_client, candidate
    ):
        avatar_intent = _avatar_intent(candidate)
        resume_intent = _resume_intent(candidate)
        assets = {
            avatar_intent.public_id: _verified_for(avatar_intent, format="png"),
            resume_intent.public_id: _verified_for(
                resume_intent, format="pdf", bytes=2048
            ),
        }
        api_client.force_authenticate(candidate)

        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            lambda intent_arg: assets[intent_arg.public_id],
        ):
            response = api_client.patch(
                "/api/v1/candidates/me",
                {
                    "avatar_upload_id": str(avatar_intent.id),
                    "resume_upload_id": str(resume_intent.id),
                },
                format="json",
            )

        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert data["avatar"] is not None
        assert data["resume"] is not None
        avatar_intent.refresh_from_db()
        resume_intent.refresh_from_db()
        assert avatar_intent.consumed_at is not None
        assert resume_intent.consumed_at is not None

    def test_replacing_avatar_cleans_up_old_asset_after_commit(
        self, api_client, candidate, django_capture_on_commit_callbacks
    ):
        first = _avatar_intent(candidate)
        second = _avatar_intent(candidate)
        api_client.force_authenticate(candidate)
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
                "/api/v1/candidates/me",
                {"avatar_upload_id": str(first.id)},
                format="json",
            )
            assert first_response.status_code == 200

            with django_capture_on_commit_callbacks(execute=True):
                second_response = api_client.patch(
                    "/api/v1/candidates/me",
                    {"avatar_upload_id": str(second.id)},
                    format="json",
                )
            assert second_response.status_code == 200

        assert len(destroyed) == 1
        assert destroyed[0][0] == first.public_id
        assert destroyed[0][1] == {
            "resource_type": "image",
            "delivery_type": "upload",
        }
        profile = CandidateProfile.objects.get(user=candidate)
        assert profile.avatar_public_id == second.public_id

    def test_removing_avatar_or_resume_is_explicit_null_and_cleans_up(
        self, api_client, candidate, django_capture_on_commit_callbacks
    ):
        avatar_intent = _avatar_intent(candidate)
        resume_intent = _resume_intent(candidate)
        profile = CandidateProfile.objects.create(
            user=candidate,
            avatar_public_id=avatar_intent.public_id,
            resume_public_id=resume_intent.public_id,
            resume_filename="resume.pdf",
            resume_bytes=100,
            resume_uploaded_at=timezone.now(),
            headline="Keep me",
        )
        api_client.force_authenticate(candidate)
        destroyed = []

        with patch(
            "apps.core.integrations.cloudinary.destroy_asset",
            lambda public_id, **kwargs: destroyed.append((public_id, kwargs)),
        ):
            with django_capture_on_commit_callbacks(execute=True):
                response = api_client.patch(
                    "/api/v1/candidates/me",
                    {
                        "avatar_upload_id": None,
                        "resume_upload_id": None,
                    },
                    format="json",
                )

        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert data["avatar"] is None
        assert data["resume"] is None
        assert data["headline"] == "Keep me"
        profile.refresh_from_db()
        assert profile.avatar_public_id == ""
        assert profile.resume_public_id == ""
        assert profile.resume_filename == ""
        assert profile.resume_bytes is None
        assert profile.resume_uploaded_at is None
        assert {item[0] for item in destroyed} == {
            avatar_intent.public_id,
            resume_intent.public_id,
        }
        cleanup_calls = {item[0]: item[1] for item in destroyed}
        assert cleanup_calls[avatar_intent.public_id] == {
            "resource_type": "image",
            "delivery_type": "upload",
        }
        assert cleanup_calls[resume_intent.public_id] == {
            "resource_type": "raw",
            "delivery_type": "authenticated",
        }

    def test_omitting_upload_id_leaves_existing_asset_unchanged(
        self, api_client, candidate, django_capture_on_commit_callbacks
    ):
        avatar_intent = _avatar_intent(candidate)
        CandidateProfile.objects.create(
            user=candidate, avatar_public_id=avatar_intent.public_id
        )
        api_client.force_authenticate(candidate)
        destroyed = []
        with patch(
            "apps.core.integrations.cloudinary.destroy_asset",
            lambda public_id, **kwargs: destroyed.append(public_id),
        ):
            with django_capture_on_commit_callbacks(execute=True):
                response = api_client.patch(
                    "/api/v1/candidates/me",
                    {"headline": "Updated"},
                    format="json",
                )
        assert response.status_code == 200
        profile = CandidateProfile.objects.get(user=candidate)
        assert profile.avatar_public_id == avatar_intent.public_id
        assert profile.headline == "Updated"
        assert destroyed == []

    def test_failed_cleanup_does_not_fail_profile_save(
        self, api_client, candidate, django_capture_on_commit_callbacks
    ):
        avatar_intent = _avatar_intent(candidate)
        CandidateProfile.objects.create(
            user=candidate, avatar_public_id=avatar_intent.public_id
        )
        api_client.force_authenticate(candidate)
        with patch(
            "apps.core.integrations.cloudinary.destroy_asset",
            lambda public_id, **kwargs: (_ for _ in ()).throw(RuntimeError("down")),
        ):
            with django_capture_on_commit_callbacks(execute=True):
                response = api_client.patch(
                    "/api/v1/candidates/me",
                    {"avatar_upload_id": None},
                    format="json",
                )
        assert response.status_code == 200
        assert CandidateProfile.objects.get(user=candidate).avatar_public_id == ""

    def test_wrong_owner_intent_is_rejected_before_cloudinary(
        self, api_client, candidate, other_candidate
    ):
        intent = _avatar_intent(other_candidate)
        api_client.force_authenticate(candidate)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset"
        ) as verify:
            response = api_client.patch(
                "/api/v1/candidates/me",
                {
                    "headline": "Must roll back",
                    "avatar_upload_id": str(intent.id),
                },
                format="json",
            )
            assert verify.call_count == 0

        assert response.status_code == 400
        assert "avatar_upload_id" in _error_fields(response)
        profile = CandidateProfile.objects.get(user=candidate)
        assert profile.headline == ""
        assert profile.avatar_public_id == ""
        intent.refresh_from_db()
        assert intent.consumed_at is None

    def test_wrong_purpose_intent_is_rejected_before_cloudinary(
        self, api_client, candidate
    ):
        resume_intent = _resume_intent(candidate)
        api_client.force_authenticate(candidate)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset"
        ) as verify:
            response = api_client.patch(
                "/api/v1/candidates/me",
                {"avatar_upload_id": str(resume_intent.id)},
                format="json",
            )
            assert verify.call_count == 0
        assert response.status_code == 400
        assert "avatar_upload_id" in _error_fields(response)
        resume_intent.refresh_from_db()
        assert resume_intent.consumed_at is None

    def test_expired_and_consumed_intents_are_rejected_before_cloudinary(
        self, api_client, candidate
    ):
        expired = _avatar_intent(
            candidate, expires_at=timezone.now() - timedelta(seconds=1)
        )
        consumed = _avatar_intent(candidate, consumed_at=timezone.now())
        api_client.force_authenticate(candidate)
        for intent in (expired, consumed):
            with patch(
                "apps.core.integrations.cloudinary.verify_asset"
            ) as verify:
                response = api_client.patch(
                    "/api/v1/candidates/me",
                    {"avatar_upload_id": str(intent.id)},
                    format="json",
                )
                assert verify.call_count == 0
            assert response.status_code == 400
            assert "avatar_upload_id" in _error_fields(response)

    def test_reused_intent_cannot_be_attached_twice(self, api_client, candidate):
        intent = _avatar_intent(candidate)
        asset = _verified_for(intent, format="png")
        api_client.force_authenticate(candidate)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            return_value=asset,
        ) as verify:
            first = api_client.patch(
                "/api/v1/candidates/me",
                {"avatar_upload_id": str(intent.id)},
                format="json",
            )
            assert first.status_code == 200
            assert verify.call_count == 1

            second = api_client.patch(
                "/api/v1/candidates/me",
                {
                    "headline": "Second attempt",
                    "avatar_upload_id": str(intent.id),
                },
                format="json",
            )
            assert verify.call_count == 1

        assert second.status_code == 400
        assert "avatar_upload_id" in _error_fields(second)
        profile = CandidateProfile.objects.get(user=candidate)
        assert profile.avatar_public_id == intent.public_id
        assert profile.headline == ""

    def test_intent_consumed_between_verify_and_lock_rolls_back(
        self, api_client, candidate
    ):
        intent = _avatar_intent(candidate)
        api_client.force_authenticate(candidate)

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
                "/api/v1/candidates/me",
                {
                    "headline": "Should not commit",
                    "avatar_upload_id": str(intent.id),
                },
                format="json",
            )

        assert response.status_code == 400
        assert "avatar_upload_id" in _error_fields(response)
        profile = CandidateProfile.objects.get(user=candidate)
        assert profile.headline == ""
        assert profile.avatar_public_id == ""

    @pytest.mark.parametrize(
        "overrides",
        [
            {
                "public_id": "devscore/candidate_avatar/other/asset",
            },
            {
                "resource_type": "raw",
            },
            {
                "delivery_type": "authenticated",
            },
            {
                "format": "gif",
            },
            {
                "bytes": 0,
            },
            {
                "bytes": 2 * 1024 * 1024 + 1,
            },
            {
                "created_at": timezone.now() - timedelta(minutes=5),
            },
            {
                "created_at": timezone.now() + timedelta(minutes=5),
            },
        ],
    )
    def test_verification_metadata_mismatch_is_rejected(
        self, api_client, candidate, overrides
    ):
        intent = _avatar_intent(candidate)
        asset = _verified_for(intent, **{"format": "png", **overrides})
        api_client.force_authenticate(candidate)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            lambda intent_arg: asset,
        ):
            response = api_client.patch(
                "/api/v1/candidates/me",
                {
                    "headline": "Must not save",
                    "avatar_upload_id": str(intent.id),
                },
                format="json",
            )

        assert response.status_code == 400
        assert "avatar_upload_id" in _error_fields(response)
        profile = CandidateProfile.objects.get(user=candidate)
        assert profile.headline == ""
        assert profile.avatar_public_id == ""
        intent.refresh_from_db()
        assert intent.consumed_at is None

    def test_missing_cloudinary_asset_is_rejected_as_field_error(
        self, api_client, candidate
    ):
        intent = _avatar_intent(candidate)
        api_client.force_authenticate(candidate)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            lambda intent_arg: (_ for _ in ()).throw(
                CloudinaryVerificationError("missing")
            ),
        ):
            response = api_client.patch(
                "/api/v1/candidates/me",
                {
                    "headline": "Must not save",
                    "avatar_upload_id": str(intent.id),
                },
                format="json",
            )

        assert response.status_code == 400
        assert "avatar_upload_id" in _error_fields(response)
        profile = CandidateProfile.objects.get(user=candidate)
        assert profile.headline == ""
        assert profile.avatar_public_id == ""
        intent.refresh_from_db()
        assert intent.consumed_at is None

    def test_cloudinary_admin_outage_returns_502_without_state_change(
        self, api_client, candidate
    ):
        intent = _avatar_intent(candidate)
        api_client.force_authenticate(candidate)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            lambda intent_arg: (_ for _ in ()).throw(CloudinaryServiceError()),
        ):
            response = api_client.patch(
                "/api/v1/candidates/me",
                {
                    "headline": "Must not save",
                    "avatar_upload_id": str(intent.id),
                },
                format="json",
            )

        assert response.status_code == 502
        assert response.json()["success"] is False
        profile = CandidateProfile.objects.get(user=candidate)
        assert profile.headline == ""
        assert profile.avatar_public_id == ""
        intent.refresh_from_db()
        assert intent.consumed_at is None

    @override_settings(CLOUDINARY_URL="")
    def test_resume_signing_requires_cloudinary_configuration(
        self, api_client, candidate
    ):
        intent = _resume_intent(candidate)
        asset = _verified_for(intent, format="pdf")
        api_client.force_authenticate(candidate)
        with patch(
            "apps.core.integrations.cloudinary.verify_asset",
            lambda intent_arg: asset,
        ):
            response = api_client.patch(
                "/api/v1/candidates/me",
                {"resume_upload_id": str(intent.id)},
                format="json",
            )
        assert response.status_code == 503
        assert response.json()["success"] is False
        intent.refresh_from_db()
        profile = CandidateProfile.objects.get(user=candidate)
        assert profile.resume_public_id == ""
        assert intent.consumed_at is None
