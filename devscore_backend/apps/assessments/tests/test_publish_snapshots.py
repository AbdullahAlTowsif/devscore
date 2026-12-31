from __future__ import annotations

import uuid
from unittest.mock import patch

import pytest

from apps.assessments.models import Assessment, AssessmentQuestion
from apps.assessments.tests.conftest import (
    create_coding_problem,
    create_mcq_problem,
    create_written_problem,
)
from apps.audit.models import AuditLog
from apps.problems.models import MCQOption, TestCase

pytestmark = pytest.mark.django_db


def _create(api_client, user, payload=None):
    api_client.force_authenticate(user)
    response = api_client.post(
        "/api/v1/assessments",
        payload or {"title": "Backend Screening"},
        format="json",
    )
    assert response.status_code == 201, response.json()
    return response.json()["data"]


def _patch(api_client, user, assessment_id, payload):
    api_client.force_authenticate(user)
    return api_client.patch(
        f"/api/v1/assessments/{assessment_id}", payload, format="json"
    )


def _put_questions(api_client, user, assessment_id, questions):
    api_client.force_authenticate(user)
    return api_client.put(
        f"/api/v1/assessments/{assessment_id}/questions",
        {"questions": questions},
        format="json",
    )


def _action(api_client, user, assessment_id, action):
    api_client.force_authenticate(user)
    return api_client.post(
        f"/api/v1/assessments/{assessment_id}/{action}", {}, format="json"
    )


def _publish(api_client, user, assessment_id):
    return _action(api_client, user, assessment_id, "publish")


class TestPublishValidation:
    def test_publish_requires_questions(self, api_client, recruiter):
        assessment = _create(api_client, recruiter)
        response = _publish(api_client, recruiter, assessment["id"])
        assert response.status_code == 400
        assert "questions" in {e["field"] for e in response.json()["errors"]}

    def test_publish_validates_duration_and_pass_mark(
        self, api_client, recruiter, written_problem
    ):
        assessment = _create(api_client, recruiter)
        _put_questions(
            api_client,
            recruiter,
            assessment["id"],
            [{"problem_id": str(written_problem.id), "points": 100}],
        )
        response = _publish(api_client, recruiter, assessment["id"])
        assert response.status_code == 400
        assert "pass_mark" in {e["field"] for e in response.json()["errors"]}

        _patch(api_client, recruiter, assessment["id"], {"pass_mark": 101})
        response = _publish(api_client, recruiter, assessment["id"])
        assert response.status_code == 400
        assert "pass_mark" in {e["field"] for e in response.json()["errors"]}

        _patch(api_client, recruiter, assessment["id"], {"pass_mark": 100})
        response = _publish(api_client, recruiter, assessment["id"])
        assert response.status_code == 200, response.json()
        assert response.json()["data"]["status"] == "published"
        assert response.json()["data"]["published_at"] is not None

    def test_publish_requires_coding_sample_and_hidden(self, api_client, recruiter, company):
        no_hidden = create_coding_problem(
            company, title="No Hidden", with_sample=True, with_hidden=False
        )
        no_sample = create_coding_problem(
            company, title="No Sample", with_sample=False, with_hidden=True
        )
        for problem in (no_hidden, no_sample):
            assessment = _create(api_client, recruiter, {"title": problem.title})
            _put_questions(
                api_client,
                recruiter,
                assessment["id"],
                [{"problem_id": str(problem.id)}],
            )
            _patch(api_client, recruiter, assessment["id"], {"pass_mark": 10})
            response = _publish(api_client, recruiter, assessment["id"])
            assert response.status_code == 400, problem.title
            assert "questions" in {
                e["field"] for e in response.json()["errors"]
            }

    def test_publish_rejects_deleted_source_problem(
        self, api_client, recruiter, written_problem
    ):
        assessment = _create(api_client, recruiter)
        _put_questions(
            api_client,
            recruiter,
            assessment["id"],
            [{"problem_id": str(written_problem.id)}],
        )
        _patch(api_client, recruiter, assessment["id"], {"pass_mark": 10})
        written_problem.delete()
        response = _publish(api_client, recruiter, assessment["id"])
        assert response.status_code == 400
        assert "questions" in {e["field"] for e in response.json()["errors"]}

    def test_publish_rejects_invalid_mcq_options(
        self, api_client, recruiter, mcq_problem
    ):
        assessment = _create(api_client, recruiter)
        _put_questions(
            api_client,
            recruiter,
            assessment["id"],
            [{"problem_id": str(mcq_problem.id)}],
        )
        _patch(api_client, recruiter, assessment["id"], {"pass_mark": 10})
        MCQOption.objects.filter(problem=mcq_problem, is_correct=True).update(
            is_correct=False
        )
        response = _publish(api_client, recruiter, assessment["id"])
        assert response.status_code == 400
        assert "questions" in {e["field"] for e in response.json()["errors"]}

    def test_publish_accepts_mcq_and_written(
        self, api_client, recruiter, mcq_problem, written_problem
    ):
        assessment = _create(api_client, recruiter)
        _put_questions(
            api_client,
            recruiter,
            assessment["id"],
            [
                {"problem_id": str(mcq_problem.id)},
                {"problem_id": str(written_problem.id)},
            ],
        )
        total = mcq_problem.points + written_problem.points
        _patch(api_client, recruiter, assessment["id"], {"pass_mark": total})
        response = _publish(api_client, recruiter, assessment["id"])
        assert response.status_code == 200, response.json()
        assert response.json()["message"] == "Assessment published."


class TestSnapshots:
    def test_publish_snapshots_full_content_without_public_ids(
        self, api_client, recruiter, company
    ):
        public_id = f"devscore/problem_image/{recruiter.id}/{uuid.uuid4().hex}"
        problem = create_coding_problem(
            company,
            statement_images=[public_id],
        )
        from apps.problems.models import Tag

        tag = Tag.objects.create(name="Arrays")
        problem.tags.set([tag])
        mcq = create_mcq_problem(company, points=50)
        assessment = _create(api_client, recruiter)
        _put_questions(
            api_client,
            recruiter,
            assessment["id"],
            [
                {"problem_id": str(problem.id), "points": 100},
                {"problem_id": str(mcq.id), "points": 50},
            ],
        )
        _patch(api_client, recruiter, assessment["id"], {"pass_mark": 100})
        response = _publish(api_client, recruiter, assessment["id"])
        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert [q["source"] for q in data["questions"]] == ["snapshot", "snapshot"]

        coding_content = data["questions"][0]["problem"]
        assert coding_content["title"] == "Two Sum"
        assert coding_content["statement"].startswith("Return indices")
        assert coding_content["tags"] == [{"id": str(tag.id), "name": "Arrays"}]
        assert coding_content["images"] == [{"url": coding_content["images"][0]["url"]}]
        assert coding_content["images"][0]["url"].startswith("https://res.cloudinary.com/")
        assert "public_id" not in coding_content["images"][0]
        assert coding_content["test_case_count"] == 2
        assert coding_content["sample_test_case_count"] == 1
        assert coding_content["hidden_test_case_count"] == 1
        assert [case["is_sample"] for case in coding_content["test_cases"]] == [
            True,
            False,
        ]
        assert [case["weight"] for case in coding_content["test_cases"]] == [1, 2]
        assert "id" not in coding_content["test_cases"][0]

        mcq_content = data["questions"][1]["problem"]
        assert mcq_content["option_count"] == 2
        assert mcq_content["options"][0]["text"] == "404 Not Found"
        assert mcq_content["options"][0]["is_correct"] is True
        assert mcq_content["options"][0]["order"] == 0
        assert mcq_content["allow_multiple_answers"] is False

        question = AssessmentQuestion.objects.get(
            assessment_id=assessment["id"], problem=problem
        )
        assert question.snapshot["problem_id"] == str(problem.id)
        assert question.snapshot["images"][0]["public_id"] == public_id
        assert question.snapshot["captured_at"]

    def test_snapshot_immutable_after_problem_edit_and_soft_delete(
        self, api_client, recruiter, company
    ):
        problem = create_coding_problem(company, title="Original Title")
        assessment = _create(api_client, recruiter)
        _put_questions(
            api_client,
            recruiter,
            assessment["id"],
            [{"problem_id": str(problem.id)}],
        )
        _patch(api_client, recruiter, assessment["id"], {"pass_mark": 10})
        assert _publish(api_client, recruiter, assessment["id"]).status_code == 200

        problem.title = "Edited Title"
        problem.statement = "Edited statement"
        problem.save()
        TestCase.objects.filter(problem=problem).update(expected_output="changed")
        problem.delete()

        api_client.force_authenticate(recruiter)
        detail = api_client.get(f"/api/v1/assessments/{assessment['id']}")
        assert detail.status_code == 200
        question = detail.json()["data"]["questions"][0]
        assert question["source"] == "snapshot"
        assert question["problem"]["title"] == "Original Title"
        assert question["problem"]["statement"].startswith("Return indices")
        assert question["problem"]["test_cases"][0]["expected_output"] == "[0,1]"

    def test_removing_referenced_problem_image_does_not_schedule_deletion(
        self, api_client, recruiter, company
    ):
        referenced_id = f"devscore/problem_image/{recruiter.id}/{uuid.uuid4().hex}"
        unreferenced_id = f"devscore/problem_image/{recruiter.id}/{uuid.uuid4().hex}"
        problem = create_coding_problem(
            company, statement_images=[referenced_id]
        )
        assessment = _create(api_client, recruiter)
        _put_questions(
            api_client,
            recruiter,
            assessment["id"],
            [{"problem_id": str(problem.id)}],
        )
        _patch(api_client, recruiter, assessment["id"], {"pass_mark": 10})
        assert _publish(api_client, recruiter, assessment["id"]).status_code == 200

        problem.statement_images = [referenced_id, unreferenced_id]
        problem.save(update_fields=["statement_images"])

        api_client.force_authenticate(recruiter)
        with patch("apps.problems.services.schedule_asset_deletion") as mock_delete:
            response = api_client.patch(
                f"/api/v1/problems/{problem.id}",
                {"image_upload_ids": []},
                format="json",
            )
            assert response.status_code == 200, response.json()
        scheduled = [call.args[0] for call in mock_delete.call_args_list]
        assert referenced_id not in scheduled
        assert unreferenced_id in scheduled


class TestDuplicateAndAudit:
    def test_duplicate_copies_content_and_republish_refreshes_snapshot(
        self, api_client, recruiter, company
    ):
        problem = create_written_problem(company, title="Original")
        source = _create(api_client, recruiter, {"title": "Source", "pass_mark": 50})
        _put_questions(
            api_client,
            recruiter,
            source["id"],
            [{"problem_id": str(problem.id), "points": 120}],
        )
        assert _publish(api_client, recruiter, source["id"]).status_code == 200

        response = _action(api_client, recruiter, source["id"], "duplicate")
        assert response.status_code == 201, response.json()
        assert response.json()["message"] == "Assessment duplicated."
        copied = response.json()["data"]
        assert copied["id"] != source["id"]
        assert copied["status"] == "draft"
        assert copied["title"] == "Source"
        assert copied["pass_mark"] == 50
        assert copied["published_at"] is None
        assert copied["questions"][0]["problem_id"] == str(problem.id)
        assert copied["questions"][0]["order"] == 0
        assert copied["questions"][0]["points"] == 120
        assert copied["questions"][0]["source"] == "snapshot"
        assert copied["questions"][0]["problem"]["title"] == "Original"

        problem.title = "Updated Problem"
        problem.points = 300
        problem.save()

        source_detail = api_client.get(f"/api/v1/assessments/{source['id']}")
        assert source_detail.json()["data"]["questions"][0]["problem"]["title"] == "Original"

        assert _publish(api_client, recruiter, copied["id"]).status_code == 200
        republished = api_client.get(f"/api/v1/assessments/{copied['id']}")
        assert republished.json()["data"]["questions"][0]["problem"]["title"] == "Updated Problem"
        assert republished.json()["data"]["questions"][0]["points"] == 120
        still_source = api_client.get(f"/api/v1/assessments/{source['id']}")
        assert still_source.json()["data"]["questions"][0]["problem"]["title"] == "Original"

    def test_duplicate_from_every_status(self, api_client, recruiter, written_problem):
        assessment = _create(api_client, recruiter)
        _put_questions(
            api_client,
            recruiter,
            assessment["id"],
            [{"problem_id": str(written_problem.id)}],
        )
        _patch(api_client, recruiter, assessment["id"], {"pass_mark": 10})

        assert _action(api_client, recruiter, assessment["id"], "duplicate").status_code == 201
        assert _publish(api_client, recruiter, assessment["id"]).status_code == 200
        assert _action(api_client, recruiter, assessment["id"], "duplicate").status_code == 201
        assert _action(api_client, recruiter, assessment["id"], "close").status_code == 200
        assert _action(api_client, recruiter, assessment["id"], "duplicate").status_code == 201
        assert _action(api_client, recruiter, assessment["id"], "archive").status_code == 200
        assert _action(api_client, recruiter, assessment["id"], "duplicate").status_code == 201
        assert Assessment.objects.filter(
            company=written_problem.company
        ).count() == 5

    def test_audit_logs_recorded_for_assessment_actions(
        self, api_client, recruiter, written_problem
    ):
        assessment = _create(api_client, recruiter)
        _put_questions(
            api_client,
            recruiter,
            assessment["id"],
            [{"problem_id": str(written_problem.id)}],
        )
        _patch(api_client, recruiter, assessment["id"], {"pass_mark": 10})
        assert _publish(api_client, recruiter, assessment["id"]).status_code == 200
        assert _action(api_client, recruiter, assessment["id"], "duplicate").status_code == 201
        assert _action(api_client, recruiter, assessment["id"], "close").status_code == 200
        assert _action(api_client, recruiter, assessment["id"], "archive").status_code == 200

        draft = _create(api_client, recruiter, {"title": "To Delete"})
        api_client.force_authenticate(recruiter)
        assert api_client.delete(f"/api/v1/assessments/{draft['id']}").status_code == 200

        actions = set(AuditLog.objects.values_list("action", flat=True))
        assert {
            "assessment.created",
            "assessment.published",
            "assessment.closed",
            "assessment.archived",
            "assessment.duplicated",
            "assessment.deleted",
        }.issubset(actions)
        publish_log = AuditLog.objects.get(action="assessment.published")
        assert publish_log.actor == recruiter
        assert publish_log.target_type == "assessment"
        assert str(publish_log.target_id) == assessment["id"]
        assert publish_log.before["status"] == "draft"
        assert publish_log.after["status"] == "published"
        assert publish_log.ip
        duplicate_log = AuditLog.objects.get(action="assessment.duplicated")
        assert duplicate_log.before["source_id"] == assessment["id"]
        assert duplicate_log.after["assessment_id"] == str(duplicate_log.target_id)
