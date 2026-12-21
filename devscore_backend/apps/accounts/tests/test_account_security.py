import re
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.google import GoogleAuthInvalid, GoogleAuthNotConfigured
from apps.accounts.models import AccountActionToken, User
from apps.accounts.services import issue_tokens_for_user
from apps.accounts.tokens import (
    InvalidActionToken,
    consume_action_token,
    hash_token,
    issue_action_token,
)

pytestmark = pytest.mark.django_db

VERIFICATION = AccountActionToken.Purpose.EMAIL_VERIFICATION
RESET = AccountActionToken.Purpose.PASSWORD_RESET


@pytest.fixture(autouse=True)
def clear_cache(settings):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "devscore-security-tests",
        }
    }
    from django.core.cache import cache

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
def unverified_candidate():
    return User.objects.create_user(
        email="unverified@example.com",
        password="StrongPass123!",
        role=User.Role.CANDIDATE,
        is_verified=False,
    )


@pytest.fixture
def demo_users():
    call_command("seed_demo_users")


def _extract_token(body: str) -> str:
    match = re.search(r"token=([A-Za-z0-9_\-]+)", body)
    assert match, "No token found in email body"
    return match.group(1)


def test_anymail_uses_configured_resend_api_key(settings):
    assert settings.ANYMAIL["RESEND_API_KEY"] == settings.RESEND_API_KEY


def _login(api_client, email: str, password: str) -> dict:
    response = api_client.post(
        "/api/v1/auth/login",
        {"email": email, "password": password},
        format="json",
    )
    assert response.status_code == 200, response.json()
    return response.json()["data"]


class TestActionTokens:
    def test_token_is_random_hashed_and_expiring(self, candidate):
        raw = issue_action_token(candidate, VERIFICATION, timedelta(hours=24))
        token = AccountActionToken.objects.get(user=candidate, purpose=VERIFICATION)

        assert token.token_hash == hash_token(raw)
        assert token.token_hash != raw
        assert raw not in token.token_hash
        assert token.used_at is None
        assert token.expires_at > timezone.now()

    def test_new_token_invalidates_previous_unused_token(self, candidate):
        first = issue_action_token(candidate, VERIFICATION, timedelta(hours=24))
        second = issue_action_token(candidate, VERIFICATION, timedelta(hours=24))

        first_row = AccountActionToken.objects.get(token_hash=hash_token(first))
        second_row = AccountActionToken.objects.get(token_hash=hash_token(second))
        assert first_row.used_at is not None
        assert second_row.used_at is None

    def test_consume_is_single_use(self, candidate):
        raw = issue_action_token(candidate, VERIFICATION, timedelta(hours=24))

        assert consume_action_token(raw, VERIFICATION) == candidate
        with pytest.raises(InvalidActionToken):
            consume_action_token(raw, VERIFICATION)

    def test_expired_token_is_rejected(self, candidate):
        raw = issue_action_token(candidate, VERIFICATION, timedelta(seconds=-1))
        with pytest.raises(InvalidActionToken):
            consume_action_token(raw, VERIFICATION)


class TestRegistrationAndVerification:
    def test_register_sends_verification_email_without_tokens(
        self, api_client, mailoutbox, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            response = api_client.post(
                "/api/v1/auth/register",
                {
                    "email": "New@Example.com",
                    "password": "StrongPass123!",
                    "role": "candidate",
                    "first_name": "New",
                    "last_name": "User",
                },
                format="json",
            )

        assert response.status_code == 201
        data = response.json()["data"]
        assert data["verification_required"] is True
        assert data["user"]["email"] == "new@example.com"
        assert data["user"]["is_verified"] is False
        assert "access" not in data and "refresh" not in data
        assert len(mailoutbox) == 1
        email = mailoutbox[0]
        assert email.to == ["new@example.com"]
        assert "/verify-email?token=" in email.body
        raw = _extract_token(email.body)
        stored = AccountActionToken.objects.get(
            user__email="new@example.com", purpose=VERIFICATION
        )
        assert stored.token_hash == hash_token(raw)
        assert raw not in stored.token_hash

    def test_unverified_login_is_blocked_with_actionable_error(
        self, api_client, unverified_candidate
    ):
        response = api_client.post(
            "/api/v1/auth/login",
            {"email": "unverified@example.com", "password": "StrongPass123!"},
            format="json",
        )
        assert response.status_code == 403
        body = response.json()
        assert body["success"] is False
        assert "verify your email" in body["message"].lower()

    def test_verify_email_then_login(self, api_client, unverified_candidate):
        raw = issue_action_token(
            unverified_candidate, VERIFICATION, timedelta(hours=24)
        )

        response = api_client.post(
            "/api/v1/auth/verify-email", {"token": raw}, format="json"
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["user"]["is_verified"] is True
        assert "access" not in data and "refresh" not in data
        unverified_candidate.refresh_from_db()
        assert unverified_candidate.is_verified is True

        login = api_client.post(
            "/api/v1/auth/login",
            {"email": "unverified@example.com", "password": "StrongPass123!"},
            format="json",
        )
        assert login.status_code == 200
        assert login.json()["data"]["access"]

    def test_reused_verification_token_fails(self, api_client, unverified_candidate):
        raw = issue_action_token(
            unverified_candidate, VERIFICATION, timedelta(hours=24)
        )
        first = api_client.post(
            "/api/v1/auth/verify-email", {"token": raw}, format="json"
        )
        assert first.status_code == 200

        second = api_client.post(
            "/api/v1/auth/verify-email", {"token": raw}, format="json"
        )
        assert second.status_code == 400
        errors = second.json()["errors"]
        assert any(error["field"] == "token" for error in errors)

    def test_expired_verification_token_fails(self, api_client, unverified_candidate):
        raw = issue_action_token(
            unverified_candidate, VERIFICATION, timedelta(seconds=-1)
        )
        response = api_client.post(
            "/api/v1/auth/verify-email", {"token": raw}, format="json"
        )
        assert response.status_code == 400
        assert any(error["field"] == "token" for error in response.json()["errors"])

    def test_resend_verification_replaces_token_and_sends_email(
        self,
        api_client,
        unverified_candidate,
        mailoutbox,
        django_capture_on_commit_callbacks,
    ):
        old = issue_action_token(
            unverified_candidate, VERIFICATION, timedelta(hours=24)
        )
        with django_capture_on_commit_callbacks(execute=True):
            response = api_client.post(
                "/api/v1/auth/resend-verification",
                {"email": "UNVERIFIED@example.com"},
                format="json",
            )

        assert response.status_code == 200
        assert len(mailoutbox) == 1
        new = _extract_token(mailoutbox[0].body)
        assert new != old
        old_row = AccountActionToken.objects.get(token_hash=hash_token(old))
        assert old_row.used_at is not None

    def test_resend_verification_is_generic_for_unknown_verified_and_demo(
        self,
        api_client,
        candidate,
        demo_users,
        mailoutbox,
        django_capture_on_commit_callbacks,
    ):
        with django_capture_on_commit_callbacks(execute=True):
            for email in (
                "missing@example.com",
                "candidate@example.com",
                "candidate@demo.devscore.test",
            ):
                response = api_client.post(
                    "/api/v1/auth/resend-verification",
                    {"email": email},
                    format="json",
                )
                assert response.status_code == 200
                assert response.json()["success"] is True
        assert len(mailoutbox) == 0


class TestPasswordReset:
    def test_forgot_password_sends_reset_email_for_active_user(
        self, api_client, candidate, mailoutbox, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            response = api_client.post(
                "/api/v1/auth/forgot-password",
                {"email": "candidate@example.com"},
                format="json",
            )

        assert response.status_code == 200
        assert len(mailoutbox) == 1
        assert "/reset-password?token=" in mailoutbox[0].body

    def test_forgot_password_is_generic_for_unknown_and_demo(
        self,
        api_client,
        demo_users,
        mailoutbox,
        django_capture_on_commit_callbacks,
    ):
        with django_capture_on_commit_callbacks(execute=True):
            for email in ("missing@example.com", "candidate@demo.devscore.test"):
                response = api_client.post(
                    "/api/v1/auth/forgot-password",
                    {"email": email},
                    format="json",
                )
                assert response.status_code == 200
                assert response.json()["success"] is True
        assert len(mailoutbox) == 0

    def test_forgot_password_works_for_google_only_account(
        self, api_client, mailoutbox, django_capture_on_commit_callbacks
    ):
        user = User.objects.create_user(
            email="googleonly@example.com",
            password=None,
            role=User.Role.CANDIDATE,
            is_verified=True,
            google_id="sub-googleonly",
        )
        assert user.has_usable_password() is False

        with django_capture_on_commit_callbacks(execute=True):
            response = api_client.post(
                "/api/v1/auth/forgot-password",
                {"email": "googleonly@example.com"},
                format="json",
            )
        assert response.status_code == 200
        assert len(mailoutbox) == 1
        assert mailoutbox[0].to == ["googleonly@example.com"]

    def test_reset_password_changes_password_verifies_and_revokes_sessions(
        self, api_client, candidate
    ):
        tokens = _login(api_client, "candidate@example.com", "StrongPass123!")
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

        raw = issue_action_token(candidate, RESET, timedelta(minutes=30))
        # Create a sibling unused token directly to ensure it is invalidated too.
        sibling = AccountActionToken.objects.create(
            user=candidate,
            purpose=RESET,
            token_hash=hash_token("sibling-token"),
            expires_at=timezone.now() + timedelta(minutes=30),
        )

        response = api_client.post(
            "/api/v1/auth/reset-password",
            {
                "token": raw,
                "password": "NewStrongPass456!",
                "password_confirm": "NewStrongPass456!",
            },
            format="json",
        )
        assert response.status_code == 200
        candidate.refresh_from_db()
        assert candidate.check_password("NewStrongPass456!")
        assert candidate.is_verified is True
        sibling.refresh_from_db()
        assert sibling.used_at is not None

        api_client.credentials()
        refresh = api_client.post(
            "/api/v1/auth/refresh-token",
            {"refresh": tokens["refresh"]},
            format="json",
        )
        assert refresh.status_code == 401

        reused = api_client.post(
            "/api/v1/auth/reset-password",
            {
                "token": raw,
                "password": "AnotherStrong789!",
                "password_confirm": "AnotherStrong789!",
            },
            format="json",
        )
        assert reused.status_code == 400
        assert any(error["field"] == "token" for error in reused.json()["errors"])

    def test_reset_password_rejects_weak_reused_mismatched_and_invalid(
        self, api_client, candidate
    ):
        raw = issue_action_token(candidate, RESET, timedelta(minutes=30))

        weak = api_client.post(
            "/api/v1/auth/reset-password",
            {"token": raw, "password": "123", "password_confirm": "123"},
            format="json",
        )
        assert weak.status_code == 400
        assert any(error["field"] == "password" for error in weak.json()["errors"])

        reused = api_client.post(
            "/api/v1/auth/reset-password",
            {
                "token": raw,
                "password": "StrongPass123!",
                "password_confirm": "StrongPass123!",
            },
            format="json",
        )
        assert reused.status_code == 400
        assert any(error["field"] == "password" for error in reused.json()["errors"])

        mismatch = api_client.post(
            "/api/v1/auth/reset-password",
            {
                "token": raw,
                "password": "NewStrongPass456!",
                "password_confirm": "DifferentPass456!",
            },
            format="json",
        )
        assert mismatch.status_code == 400
        assert any(
            error["field"] == "password_confirm"
            for error in mismatch.json()["errors"]
        )

        # The token was never consumed because validation failed.
        invalid = api_client.post(
            "/api/v1/auth/reset-password",
            {
                "token": "not-a-real-token",
                "password": "NewStrongPass456!",
                "password_confirm": "NewStrongPass456!",
            },
            format="json",
        )
        assert invalid.status_code == 400
        errors = invalid.json()["errors"]
        assert any(
            error["field"] == "token" and "invalid or has expired" in error["message"]
            for error in errors
        )

    def test_reset_password_verifies_unverified_google_only_account(
        self, api_client
    ):
        user = User.objects.create_user(
            email="pending@example.com",
            password=None,
            role=User.Role.CANDIDATE,
            is_verified=False,
            google_id="sub-pending-unverified",
        )
        raw = issue_action_token(user, RESET, timedelta(minutes=30))

        response = api_client.post(
            "/api/v1/auth/reset-password",
            {
                "token": raw,
                "password": "NewStrongPass456!",
                "password_confirm": "NewStrongPass456!",
            },
            format="json",
        )
        assert response.status_code == 200
        user.refresh_from_db()
        assert user.is_verified is True
        assert user.check_password("NewStrongPass456!")

        login = api_client.post(
            "/api/v1/auth/login",
            {"email": "pending@example.com", "password": "NewStrongPass456!"},
            format="json",
        )
        assert login.status_code == 200

    def test_expired_reset_token_fails(self, api_client, candidate):
        raw = issue_action_token(candidate, RESET, timedelta(seconds=-1))
        response = api_client.post(
            "/api/v1/auth/reset-password",
            {
                "token": raw,
                "password": "NewStrongPass456!",
                "password_confirm": "NewStrongPass456!",
            },
            format="json",
        )
        assert response.status_code == 400
        assert any(error["field"] == "token" for error in response.json()["errors"])


class TestChangePassword:
    def test_change_password_requires_authentication(self, api_client):
        response = api_client.post(
            "/api/v1/auth/change-password",
            {
                "current_password": "StrongPass123!",
                "new_password": "NewStrongPass456!",
                "new_password_confirm": "NewStrongPass456!",
            },
            format="json",
        )
        assert response.status_code == 401

    def test_change_password_revokes_old_sessions_and_returns_fresh_tokens(
        self, api_client, candidate
    ):
        tokens = _login(api_client, "candidate@example.com", "StrongPass123!")
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

        response = api_client.post(
            "/api/v1/auth/change-password",
            {
                "current_password": "StrongPass123!",
                "new_password": "NewStrongPass456!",
                "new_password_confirm": "NewStrongPass456!",
            },
            format="json",
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["user"]["email"] == "candidate@example.com"
        assert data["access"] and data["refresh"]
        assert data["refresh"] != tokens["refresh"]
        candidate.refresh_from_db()
        assert candidate.check_password("NewStrongPass456!")

        api_client.credentials()
        old_refresh = api_client.post(
            "/api/v1/auth/refresh-token",
            {"refresh": tokens["refresh"]},
            format="json",
        )
        assert old_refresh.status_code == 401

        new_refresh = api_client.post(
            "/api/v1/auth/refresh-token",
            {"refresh": data["refresh"]},
            format="json",
        )
        assert new_refresh.status_code == 200

    def test_change_password_validation_errors(self, api_client, candidate):
        api_client.force_authenticate(candidate)

        wrong_current = api_client.post(
            "/api/v1/auth/change-password",
            {
                "current_password": "WrongPass123!",
                "new_password": "NewStrongPass456!",
                "new_password_confirm": "NewStrongPass456!",
            },
            format="json",
        )
        assert wrong_current.status_code == 400
        assert any(
            error["field"] == "current_password"
            for error in wrong_current.json()["errors"]
        )

        weak = api_client.post(
            "/api/v1/auth/change-password",
            {
                "current_password": "StrongPass123!",
                "new_password": "123",
                "new_password_confirm": "123",
            },
            format="json",
        )
        assert weak.status_code == 400
        assert any(error["field"] == "new_password" for error in weak.json()["errors"])

        reuse = api_client.post(
            "/api/v1/auth/change-password",
            {
                "current_password": "StrongPass123!",
                "new_password": "StrongPass123!",
                "new_password_confirm": "StrongPass123!",
            },
            format="json",
        )
        assert reuse.status_code == 400
        assert any(error["field"] == "new_password" for error in reuse.json()["errors"])

        mismatch = api_client.post(
            "/api/v1/auth/change-password",
            {
                "current_password": "StrongPass123!",
                "new_password": "NewStrongPass456!",
                "new_password_confirm": "OtherStrong456!",
            },
            format="json",
        )
        assert mismatch.status_code == 400
        assert any(
            error["field"] == "new_password_confirm"
            for error in mismatch.json()["errors"]
        )

    def test_demo_user_cannot_change_password(self, api_client, demo_users):
        demo = User.objects.get(email="candidate@demo.devscore.test")
        api_client.force_authenticate(demo)

        response = api_client.post(
            "/api/v1/auth/change-password",
            {
                "current_password": "DemoPassword123!",
                "new_password": "NewStrongPass456!",
                "new_password_confirm": "NewStrongPass456!",
            },
            format="json",
        )
        assert response.status_code == 403


class TestGoogleLogin:
    @pytest.fixture
    def google_claims(self):
        return {
            "sub": "google-sub-1",
            "email": "Google.User@Example.com",
            "email_verified": True,
            "given_name": "Google",
            "family_name": "User",
        }

    @pytest.fixture
    def mock_google(self, monkeypatch, google_claims):
        def fake_verify(token: str):
            assert token == "fake-google-id-token"
            return dict(google_claims)

        monkeypatch.setattr(
            "apps.accounts.services.verify_google_id_token", fake_verify
        )
        return fake_verify

    def _payload(self, **overrides):
        payload = {"id_token": "fake-google-id-token"}
        payload.update(overrides)
        return payload

    def test_new_google_user_requires_role(self, api_client, mock_google):
        response = api_client.post(
            "/api/v1/auth/google", self._payload(), format="json"
        )
        assert response.status_code == 400
        assert any(error["field"] == "role" for error in response.json()["errors"])

    def test_new_google_candidate_is_verified(self, api_client, mock_google):
        response = api_client.post(
            "/api/v1/auth/google",
            self._payload(role="candidate"),
            format="json",
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["user"]["email"] == "google.user@example.com"
        assert data["user"]["role"] == "candidate"
        assert data["user"]["is_verified"] is True
        assert data["user"]["has_password"] is False
        assert data["access"] and data["refresh"]

        user = User.objects.get(email="google.user@example.com")
        assert user.google_id == "google-sub-1"
        assert user.is_verified is True
        assert user.has_usable_password() is False

    def test_new_google_recruiter(self, api_client, mock_google):
        response = api_client.post(
            "/api/v1/auth/google",
            self._payload(role="recruiter"),
            format="json",
        )
        assert response.status_code == 200
        assert response.json()["data"]["user"]["role"] == "recruiter"

    def test_google_rejects_admin_role(self, api_client, mock_google):
        response = api_client.post(
            "/api/v1/auth/google", self._payload(role="admin"), format="json"
        )
        assert response.status_code == 400
        assert any(error["field"] == "role" for error in response.json()["errors"])

    def test_existing_google_user_logs_in_without_role_and_keeps_role(
        self, api_client, mock_google
    ):
        user = User.objects.create_user(
            email="google.user@example.com",
            password=None,
            role=User.Role.RECRUITER,
            is_verified=True,
            google_id="google-sub-1",
        )
        response = api_client.post(
            "/api/v1/auth/google",
            self._payload(role="candidate"),
            format="json",
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["user"]["id"] == str(user.id)
        assert data["user"]["role"] == "recruiter"
        user.refresh_from_db()
        assert user.role == User.Role.RECRUITER

    def test_existing_email_is_linked_and_verified(self, api_client, mock_google):
        user = User.objects.create_user(
            email="google.user@example.com",
            password="StrongPass123!",
            role=User.Role.CANDIDATE,
            is_verified=False,
            google_id=None,
        )
        response = api_client.post(
            "/api/v1/auth/google",
            self._payload(role="recruiter"),
            format="json",
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["user"]["id"] == str(user.id)
        assert data["user"]["role"] == "candidate"
        user.refresh_from_db()
        assert user.google_id == "google-sub-1"
        assert user.is_verified is True
        assert user.role == User.Role.CANDIDATE

    def test_email_linked_to_other_google_account_conflicts(
        self, api_client, mock_google
    ):
        User.objects.create_user(
            email="google.user@example.com",
            password=None,
            role=User.Role.CANDIDATE,
            is_verified=True,
            google_id="different-google-sub",
        )
        response = api_client.post(
            "/api/v1/auth/google",
            self._payload(role="candidate"),
            format="json",
        )
        assert response.status_code == 409

    def test_inactive_account_is_blocked(self, api_client, mock_google):
        User.objects.create_user(
            email="google.user@example.com",
            password=None,
            role=User.Role.CANDIDATE,
            is_verified=True,
            google_id="google-sub-1",
            is_active=False,
        )
        response = api_client.post(
            "/api/v1/auth/google",
            self._payload(role="candidate"),
            format="json",
        )
        assert response.status_code == 403

    def test_demo_email_cannot_use_google(
        self, api_client, demo_users, monkeypatch
    ):
        demo_claims = {
            "sub": "demo-google-sub",
            "email": "candidate@demo.devscore.test",
            "email_verified": True,
        }
        monkeypatch.setattr(
            "apps.accounts.services.verify_google_id_token",
            lambda token: dict(demo_claims),
        )
        response = api_client.post(
            "/api/v1/auth/google",
            self._payload(),
            format="json",
        )
        assert response.status_code == 403

    def test_invalid_google_credential_returns_401(self, api_client, monkeypatch):
        def fail(token: str):
            raise GoogleAuthInvalid()

        monkeypatch.setattr("apps.accounts.services.verify_google_id_token", fail)
        response = api_client.post(
            "/api/v1/auth/google",
            {"id_token": "bad", "role": "candidate"},
            format="json",
        )
        assert response.status_code == 401

    def test_unconfigured_google_returns_503(self, api_client, monkeypatch):
        def fail(token: str):
            raise GoogleAuthNotConfigured()

        monkeypatch.setattr("apps.accounts.services.verify_google_id_token", fail)
        response = api_client.post(
            "/api/v1/auth/google",
            {"id_token": "anything", "role": "candidate"},
            format="json",
        )
        assert response.status_code == 503


class TestLogoutAndAuthentication:
    def test_logout_rejects_refresh_token_of_another_user(
        self, api_client, candidate
    ):
        other = User.objects.create_user(
            email="other@example.com",
            password="StrongPass123!",
            role=User.Role.RECRUITER,
            is_verified=True,
        )
        other_tokens = _login(api_client, "other@example.com", "StrongPass123!")
        candidate_tokens = _login(api_client, "candidate@example.com", "StrongPass123!")

        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {candidate_tokens['access']}")
        response = api_client.post(
            "/api/v1/auth/logout",
            {"refresh": other_tokens["refresh"]},
            format="json",
        )
        assert response.status_code == 403
        other.refresh_from_db()

        api_client.credentials()
        still_valid = api_client.post(
            "/api/v1/auth/refresh-token",
            {"refresh": other_tokens["refresh"]},
            format="json",
        )
        assert still_valid.status_code == 200

    def test_verified_authentication_rejects_unverified_access_token(
        self, api_client, unverified_candidate
    ):
        tokens = issue_tokens_for_user(unverified_candidate)
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        response = api_client.get("/api/v1/users/me")
        assert response.status_code == 401

    def test_refresh_rejects_unverified_user(self, api_client, unverified_candidate):
        tokens = issue_tokens_for_user(unverified_candidate)
        response = api_client.post(
            "/api/v1/auth/refresh-token",
            {"refresh": tokens["refresh"]},
            format="json",
        )
        assert response.status_code == 401


class TestSecurityThrottles:
    def test_forgot_password_is_throttled_per_email_and_ip(self, api_client):
        for _ in range(5):
            response = api_client.post(
                "/api/v1/auth/forgot-password",
                {"email": "missing@example.com"},
                format="json",
            )
            assert response.status_code == 200
        blocked = api_client.post(
            "/api/v1/auth/forgot-password",
            {"email": "missing@example.com"},
            format="json",
        )
        assert blocked.status_code == 429

    def test_resend_verification_is_throttled(self, api_client):
        for _ in range(5):
            response = api_client.post(
                "/api/v1/auth/resend-verification",
                {"email": "missing@example.com"},
                format="json",
            )
            assert response.status_code == 200
        blocked = api_client.post(
            "/api/v1/auth/resend-verification",
            {"email": "missing@example.com"},
            format="json",
        )
        assert blocked.status_code == 429
