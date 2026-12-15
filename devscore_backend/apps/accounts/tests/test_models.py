import pytest
from django.contrib.auth import get_user_model

User = get_user_model()


@pytest.mark.django_db
def test_create_user_defaults_to_candidate():
    user = User.objects.create_user(email="candidate@example.com", password="secret123")

    assert user.role == User.Role.CANDIDATE
    assert user.is_staff is False
    assert user.check_password("secret123")


@pytest.mark.django_db
def test_create_superuser_is_admin():
    user = User.objects.create_superuser(email="admin@example.com", password="secret123")

    assert user.role == User.Role.ADMIN
    assert user.is_staff is True
    assert user.is_superuser is True
    assert user.is_verified is True
