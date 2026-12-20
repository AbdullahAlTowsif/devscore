import jwt
import pytest
from django.core.cache import cache
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.accounts.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_cache(settings):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "devscore-tests",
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
def demo_users():
    call_command("seed_demo_users")


def _register_payload(**overrides):
    payload = {
        "email": "new@example.com",
        "password": "StrongPass123!",
        "role": "candidate",
        "first_name": "New",
        "last_name": "User",
    }
    payload.update(overrides)
    return payload


class TestRegister:
    def test_register_candidate_creates_unverified_account_without_tokens(
        self, api_client
    ):
        response = api_client.post(
            "/api/v1/auth/register", _register_payload(), format="json"
        )
        assert response.status_code == 201
        body = response.json()
        assert body["success"] is True
        data = body["data"]
        assert data["user"]["email"] == "new@example.com"
        assert data["user"]["role"] == "candidate"
        assert data["user"]["is_demo"] is False
        assert data["user"]["is_verified"] is False
        assert data["verification_required"] is True
        assert "access" not in data
        assert "refresh" not in data
        user = User.objects.get(email="new@example.com")
        assert user.is_verified is False
        assert user.check_password("StrongPass123!")

    def test_register_recruiter(self, api_client):
        response = api_client.post(
            "/api/v1/auth/register",
            _register_payload(email="recruiter@example.com", role="recruiter"),
            format="json",
        )
        assert response.status_code == 201
        assert response.json()["data"]["user"]["role"] == "recruiter"

    def test_register_rejects_admin_role(self, api_client):
        response = api_client.post(
            "/api/v1/auth/register",
            _register_payload(role="admin"),
            format="json",
        )
        assert response.status_code == 400
        assert response.json()["success"] is False

    def test_register_duplicate_email(self, api_client, candidate):
        response = api_client.post(
            "/api/v1/auth/register",
            _register_payload(email="Candidate@Example.com"),
            format="json",
        )
        assert response.status_code == 400
        fields = {e["field"] for e in response.json()["errors"]}
        assert "email" in fields

    def test_register_weak_password(self, api_client):
        response = api_client.post(
            "/api/v1/auth/register",
            _register_payload(password="123"),
            format="json",
        )
        assert response.status_code == 400
        fields = {e["field"] for e in response.json()["errors"]}
        assert "password" in fields

    def test_register_password_mismatch(self, api_client):
        response = api_client.post(
            "/api/v1/auth/register",
            _register_payload(password_confirm="DifferentPass123!"),
            format="json",
        )
        assert response.status_code == 400
        fields = {e["field"] for e in response.json()["errors"]}
        assert "password_confirm" in fields

    def test_register_invalid_email(self, api_client):
        response = api_client.post(
            "/api/v1/auth/register",
            _register_payload(email="not-an-email"),
            format="json",
        )
        assert response.status_code == 400


class TestLogin:
    def test_login_success(self, api_client, candidate):
        response = api_client.post(
            "/api/v1/auth/login",
            {"email": "Candidate@Example.com", "password": "StrongPass123!"},
            format="json",
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["user"]["email"] == "candidate@example.com"
        assert data["access"] and data["refresh"]

    def test_login_wrong_password(self, api_client, candidate):
        response = api_client.post(
            "/api/v1/auth/login",
            {"email": "candidate@example.com", "password": "WrongPass123!"},
            format="json",
        )
        assert response.status_code == 401
        assert response.json()["success"] is False

    def test_login_inactive_account(self, api_client, candidate):
        candidate.is_active = False
        candidate.save(update_fields=["is_active"])
        response = api_client.post(
            "/api/v1/auth/login",
            {"email": "candidate@example.com", "password": "StrongPass123!"},
            format="json",
        )
        assert response.status_code == 401

    def test_login_is_throttled_after_five_attempts(self, api_client, candidate):
        for _ in range(5):
            api_client.post(
                "/api/v1/auth/login",
                {"email": "candidate@example.com", "password": "WrongPass123!"},
                format="json",
            )
        response = api_client.post(
            "/api/v1/auth/login",
            {"email": "candidate@example.com", "password": "WrongPass123!"},
            format="json",
        )
        assert response.status_code == 429

    def test_token_contains_role_claims(self, api_client, candidate):
        response = api_client.post(
            "/api/v1/auth/login",
            {"email": "candidate@example.com", "password": "StrongPass123!"},
            format="json",
        )
        access = response.json()["data"]["access"]
        header = jwt.get_unverified_header(access)
        payload = jwt.decode(access, options={"verify_signature": False})
        assert header["alg"] == "RS256"
        assert payload["role"] == "candidate"
        assert payload["email"] == "candidate@example.com"


class TestRefreshAndLogout:
    def _login(self, api_client, candidate):
        response = api_client.post(
            "/api/v1/auth/login",
            {"email": "candidate@example.com", "password": "StrongPass123!"},
            format="json",
        )
        return response.json()["data"]

    def test_refresh_rotates_and_blacklists_old_token(self, api_client, candidate):
        tokens = self._login(api_client, candidate)
        old_refresh = tokens["refresh"]
        response = api_client.post(
            "/api/v1/auth/refresh-token", {"refresh": old_refresh}, format="json"
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["access"]
        assert data["refresh"] != old_refresh

        reused = api_client.post(
            "/api/v1/auth/refresh-token", {"refresh": old_refresh}, format="json"
        )
        assert reused.status_code == 401

    def test_logout_blacklists_refresh_token(self, api_client, candidate):
        tokens = self._login(api_client, candidate)
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        response = api_client.post(
            "/api/v1/auth/logout", {"refresh": tokens["refresh"]}, format="json"
        )
        assert response.status_code == 200

        refresh = api_client.post(
            "/api/v1/auth/refresh-token",
            {"refresh": tokens["refresh"]},
            format="json",
        )
        assert refresh.status_code == 401

    def test_logout_requires_authentication(self, api_client):
        response = api_client.post(
            "/api/v1/auth/logout", {"refresh": "anything"}, format="json"
        )
        assert response.status_code == 401

    def test_refresh_invalid_token(self, api_client):
        response = api_client.post(
            "/api/v1/auth/refresh-token", {"refresh": "not-a-token"}, format="json"
        )
        assert response.status_code == 401


class TestMe:
    def test_me_requires_authentication(self, api_client):
        response = api_client.get("/api/v1/users/me")
        assert response.status_code == 401
        assert response.json()["success"] is False

    def test_me_returns_current_user(self, api_client, candidate):
        api_client.force_authenticate(candidate)
        response = api_client.get("/api/v1/users/me")
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["email"] == "candidate@example.com"
        assert data["role"] == "candidate"

    def test_me_patch_updates_names(self, api_client, candidate):
        api_client.force_authenticate(candidate)
        response = api_client.patch(
            "/api/v1/users/me",
            {"first_name": "Updated", "last_name": "Name"},
            format="json",
        )
        assert response.status_code == 200
        candidate.refresh_from_db()
        assert candidate.first_name == "Updated"
        assert candidate.last_name == "Name"

    def test_me_patch_rejects_protected_fields(self, api_client, candidate):
        api_client.force_authenticate(candidate)
        response = api_client.patch(
            "/api/v1/users/me", {"role": "admin"}, format="json"
        )
        assert response.status_code == 400
        fields = {e["field"] for e in response.json()["errors"]}
        assert "role" in fields

    def test_demo_user_cannot_patch_me(self, api_client, demo_users, candidate):
        demo = User.objects.get(email="candidate@demo.devscore.test")
        api_client.force_authenticate(demo)
        response = api_client.patch(
            "/api/v1/users/me", {"first_name": "Hacked"}, format="json"
        )
        assert response.status_code == 403
        demo.refresh_from_db()
        assert demo.first_name == "Demo"


class TestDemoLogin:
    def test_demo_login_each_role(self, api_client, demo_users):
        for role, email in [
            ("admin", "admin@demo.devscore.test"),
            ("recruiter", "recruiter@demo.devscore.test"),
            ("candidate", "candidate@demo.devscore.test"),
        ]:
            response = api_client.post(
                "/api/v1/auth/demo-login", {"role": role}, format="json"
            )
            assert response.status_code == 200
            data = response.json()["data"]
            assert data["user"]["email"] == email
            assert data["user"]["role"] == role
            assert data["user"]["is_demo"] is True
            assert data["access"] and data["refresh"]

    def test_demo_login_invalid_role(self, api_client):
        response = api_client.post(
            "/api/v1/auth/demo-login", {"role": "superuser"}, format="json"
        )
        assert response.status_code == 400

    def test_demo_login_missing_seed(self, api_client):
        response = api_client.post(
            "/api/v1/auth/demo-login", {"role": "candidate"}, format="json"
        )
        assert response.status_code == 404

    def test_seed_command_is_idempotent(self, demo_users):
        call_command("seed_demo_users")
        assert User.objects.filter(is_demo=True).count() == 3
        admin = User.objects.get(email="admin@demo.devscore.test")
        assert admin.role == User.Role.ADMIN
        assert admin.is_verified is True
