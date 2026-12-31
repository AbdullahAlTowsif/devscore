from __future__ import annotations

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.companies.models import Company
from apps.problems.models import MCQOption, Problem, TestCase

FAKE_CLOUDINARY_URL = "cloudinary://testkey:testsecret@testcloud"


@pytest.fixture(autouse=True)
def test_settings(settings):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "devscore-assessment-tests",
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


def create_coding_problem(
    company,
    *,
    title="Two Sum",
    points=100,
    with_sample=True,
    with_hidden=True,
    statement_images=None,
):
    problem = Problem.objects.create(
        company=company,
        type=Problem.Type.CODING,
        title=title,
        statement="Return indices of two numbers that add up to target.",
        constraints="- 2 <= nums.length <= 10^4",
        difficulty=Problem.Difficulty.EASY,
        points=points,
        allowed_languages=["python", "javascript"],
        starter_code={"python": "def two_sum(nums, target):\n    pass\n"},
        time_limit_ms=2000,
        memory_limit_mb=256,
        statement_images=list(statement_images or []),
    )
    if with_sample:
        TestCase.objects.create(
            problem=problem,
            input="[2,7,11,15]\n9",
            expected_output="[0,1]",
            is_sample=True,
            weight=1,
        )
    if with_hidden:
        TestCase.objects.create(
            problem=problem,
            input="[3,3]\n6",
            expected_output="[0,1]",
            is_sample=False,
            weight=2,
        )
    return problem


def create_mcq_problem(company, *, title="HTTP Status Codes", points=50):
    problem = Problem.objects.create(
        company=company,
        type=Problem.Type.MCQ,
        title=title,
        statement="Which status means not found?",
        difficulty=Problem.Difficulty.MEDIUM,
        points=points,
        allow_multiple_answers=False,
    )
    MCQOption.objects.create(
        problem=problem, text="404 Not Found", is_correct=True, order=0
    )
    MCQOption.objects.create(
        problem=problem, text="200 OK", is_correct=False, order=1
    )
    return problem


def create_written_problem(company, *, title="Design a Rate Limiter", points=300):
    return Problem.objects.create(
        company=company,
        type=Problem.Type.WRITTEN,
        title=title,
        statement="Describe a distributed rate limiter.",
        difficulty=Problem.Difficulty.HARD,
        points=points,
    )


@pytest.fixture
def coding_problem(company):
    return create_coding_problem(company)


@pytest.fixture
def mcq_problem(company):
    return create_mcq_problem(company)


@pytest.fixture
def written_problem(company):
    return create_written_problem(company)


def create_assessment(api_client, user, payload=None):
    api_client.force_authenticate(user)
    response = api_client.post(
        "/api/v1/assessments",
        payload or {"title": "Backend Screening"},
        format="json",
    )
    assert response.status_code == 201, response.json()
    return response.json()["data"]


def set_questions(api_client, user, assessment_id, items):
    api_client.force_authenticate(user)
    response = api_client.put(
        f"/api/v1/assessments/{assessment_id}/questions",
        {"questions": items},
        format="json",
    )
    return response


def error_fields(response):
    return {error["field"] for error in response.json()["errors"]}
