"""Idempotently create the three demo accounts used by one-click demo login."""

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import User


class Command(BaseCommand):
    help = "Create or refresh the seeded Admin, Recruiter and Candidate demo users."

    @transaction.atomic
    def handle(self, *args, **options) -> None:
        password = settings.DEMO_PASSWORD
        accounts = [
            (settings.DEMO_ADMIN_EMAIL, User.Role.ADMIN, "Demo", "Admin", True),
            (
                settings.DEMO_RECRUITER_EMAIL,
                User.Role.RECRUITER,
                "Demo",
                "Recruiter",
                False,
            ),
            (
                settings.DEMO_CANDIDATE_EMAIL,
                User.Role.CANDIDATE,
                "Demo",
                "Candidate",
                False,
            ),
        ]

        for email, role, first_name, last_name, is_staff in accounts:
            normalized = email.strip().lower()
            user, _created = User.objects.get_or_create(
                email=normalized,
                defaults={
                    "role": role,
                    "first_name": first_name,
                    "last_name": last_name,
                    "is_staff": is_staff,
                    "is_superuser": is_staff,
                    "is_verified": True,
                    "is_active": True,
                    "is_demo": True,
                },
            )
            user.role = role
            user.first_name = first_name
            user.last_name = last_name
            user.is_staff = is_staff
            user.is_superuser = is_staff
            user.is_verified = True
            user.is_active = True
            user.is_demo = True
            user.set_password(password)
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Demo {role} account ready: {normalized}"))
