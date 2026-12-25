from __future__ import annotations

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.companies.models import Company

FAKE_CLOUDINARY_URL = "cloudinary://testkey:testsecret@testcloud"


@pytest.fixture(autouse=True)
def test_settings(settings):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "devscore-problem-tests",
        }
    }
    settings.CLOUDINARY_URL = FAKE_CLOUDINARY_URL
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api_client():
    return APIClient()


def _make_user(email, role, **extra):
    return User.objects.create_user(
        email=email,
        password="StrongPass123!",
        role=role,
        is_verified=True,
        **extra,
    )


@pytest.fixture
def recruiter():
    return _make_user("recruiter@example.com", User.Role.RECRUITER)


@pytest.fixture
def other_recruiter():
    return _make_user("other-recruiter@example.com", User.Role.RECRUITER)


@pytest.fixture
def candidate():
    return _make_user("candidate@example.com", User.Role.CANDIDATE)


@pytest.fixture
def admin():
    return _make_user(
        "admin@example.com",
        User.Role.ADMIN,
        is_staff=True,
        is_superuser=True,
    )


@pytest.fixture
def demo_recruiter():
    return _make_user(
        "demo-recruiter@example.com",
        User.Role.RECRUITER,
        is_demo=True,
    )


@pytest.fixture
def company(recruiter):
    return Company.objects.create(owner=recruiter, name="Acme")


@pytest.fixture
def other_company(other_recruiter):
    return Company.objects.create(owner=other_recruiter, name="Other Co")


def coding_payload(**overrides):
    payload = {
        "type": "coding",
        "title": "Two Sum",
        "statement": "Return indices of two numbers that add up to target.",
        "constraints": "- 2 <= nums.length <= 10^4",
        "difficulty": "easy",
        "points": 100,
        "tags": ["Arrays", "hash-table"],
        "allowed_languages": ["python", "javascript"],
        "starter_code": {
            "python": "def two_sum(nums, target):\n    pass\n",
            "javascript": "function twoSum(nums, target) {}\n",
        },
        "time_limit_ms": 2000,
        "memory_limit_mb": 256,
        "test_cases": [
            {
                "input": "[2,7,11,15]\n9",
                "expected_output": "[0,1]",
                "is_sample": True,
                "weight": 1,
            },
            {
                "input": "[3,3]\n6",
                "expected_output": "[0,1]",
                "is_sample": False,
                "weight": 2,
            },
        ],
    }
    payload.update(overrides)
    return payload


def mcq_payload(**overrides):
    payload = {
        "type": "mcq",
        "title": "HTTP Status Codes",
        "statement": "Which status means not found?",
        "difficulty": "medium",
        "points": 50,
        "tags": ["web"],
        "allow_multiple_answers": False,
        "options": [
            {"text": "404 Not Found", "is_correct": True},
            {"text": "200 OK", "is_correct": False},
        ],
    }
    payload.update(overrides)
    return payload


def written_payload(**overrides):
    payload = {
        "type": "written",
        "title": "Design a Rate Limiter",
        "statement": "Describe a distributed rate limiter.",
        "difficulty": "hard",
        "points": 300,
        "tags": ["system-design"],
    }
    payload.update(overrides)
    return payload


def error_fields(response):
    return {error["field"] for error in response.json()["errors"]}
