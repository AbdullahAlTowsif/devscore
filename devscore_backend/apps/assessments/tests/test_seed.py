from __future__ import annotations

import pytest
from django.core.management import call_command

from apps.accounts.models import User
from apps.assessments.models import Assessment, AssessmentQuestion

pytestmark = pytest.mark.django_db


def test_seed_demo_users_creates_single_published_assessment(api_client):
    call_command("seed_demo_users")
    call_command("seed_demo_users")

    assessments = Assessment.all_objects.filter(title="Full-Stack Screening")
    assert assessments.count() == 1
    assessment = assessments.get()
    assert assessment.status == Assessment.Status.PUBLISHED
    assert assessment.published_at is not None
    questions = list(AssessmentQuestion.objects.filter(assessment=assessment))
    assert len(questions) == 4
    assert all(question.snapshot for question in questions)
    assert {question.snapshot["type"] for question in questions} == {
        "coding",
        "mcq",
        "written",
    }

    demo_recruiter = User.objects.get(email="recruiter@demo.devscore.test")
    api_client.force_authenticate(demo_recruiter)
    listing = api_client.get("/api/v1/assessments")
    assert listing.status_code == 200
    assert listing.json()["data"]["meta"]["total"] == 1
    detail = api_client.get(f"/api/v1/assessments/{assessment.id}")
    assert detail.status_code == 200
    assert detail.json()["data"]["status"] == "published"
    assert detail.json()["data"]["questions"][0]["source"] == "snapshot"
    assert api_client.post(
        "/api/v1/assessments", {"title": "Blocked"}, format="json"
    ).status_code == 403
