"""Read queries for the accounts app."""

from .models import User


def get_user_by_email(email: str) -> User | None:
    return User.objects.filter(email__iexact=email.strip()).first()


def get_demo_user(role: str) -> User | None:
    return User.objects.filter(
        role=role,
        is_demo=True,
        is_active=True,
    ).order_by("date_joined").first()
