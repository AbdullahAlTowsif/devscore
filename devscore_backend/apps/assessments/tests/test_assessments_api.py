from __future__ import annotations

import uuid

import pytest

from apps.assessments.models import Assessment
from apps.assessments.tests.conftest import create_written_problem

pytestmark = pytest.mark.django_db

LIST_ITEM_KEYS = {
    "id",
    "title",
    "status",
    "duration_minutes",
    "pass_mark",
    "shuffle_questions",
    "shuffle_options",
    "question_count",
    "total_points",
    "published_at",
    "closed_at",
    "archived_at",
    "created_at",
    "updated_at",
}

DETAIL_KEYS = LIST_ITEM_KEYS | {"instructions", "questions"}


def _create(api_client, user, payload=None):
    api_client.force_authenticate(user)
    response = api_client.post(
        "/api/v1/assessments",
        payload or {"title": "Backend Screening"},
        format="json",
    )
    assert response.status_code == 201, response.json()
    return response.json()["data"]


def _update(api_client, user, assessment_id, payload):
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
    return api_client.post(f"/api/v1/assessments/{assessment_id}/{action}", {}, format="json")


def _publish(api_client, user, assessment, questions):
    response = _put_questions(api_client, user, assessment["id"], questions)
    assert response.status_code == 200, response.json()
    response = _update(api_client, user, assessment["id"], {"pass_mark": 1})
    assert response.status_code == 200, response.json()
    response = _action(api_client, user, assessment["id"], "publish")
    assert response.status_code == 200, response.json()
    return response.json()["data"]


class TestAssessmentPermissions:
    def test_unauthenticated_is_401(self, api_client, company):
        assessment = Assessment.objects.create(company=company, title="Draft")
        requests = [
            ("get", "/api/v1/assessments"),
            ("post", "/api/v1/assessments"),
            ("get", f"/api/v1/assessments/{assessment.id}"),
            ("patch", f"/api/v1/assessments/{assessment.id}"),
            ("delete", f"/api/v1/assessments/{assessment.id}"),
            ("put", f"/api/v1/assessments/{assessment.id}/questions"),
            ("post", f"/api/v1/assessments/{assessment.id}/publish"),
            ("post", f"/api/v1/assessments/{assessment.id}/close"),
            ("post", f"/api/v1/assessments/{assessment.id}/archive"),
            ("post", f"/api/v1/assessments/{assessment.id}/duplicate"),
        ]
        for method, url in requests:
            call = getattr(api_client, method)
            response = (
                call(url, {}, format="json")
                if method in {"post", "patch", "put"}
                else call(url)
            )
            assert response.status_code == 401, (method, url)
            assert response.json()["success"] is False

    def test_candidate_and_admin_are_403(
        self, api_client, candidate, admin, company
    ):
        assessment = Assessment.objects.create(company=company, title="Draft")
        for user in (candidate, admin):
            api_client.force_authenticate(user)
            assert api_client.get("/api/v1/assessments").status_code == 403
            assert api_client.post(
                "/api/v1/assessments", {"title": "No"}, format="json"
            ).status_code == 403
            assert api_client.get(
                f"/api/v1/assessments/{assessment.id}"
            ).status_code == 403
            assert api_client.patch(
                f"/api/v1/assessments/{assessment.id}",
                {"title": "No"},
                format="json",
            ).status_code == 403
            assert api_client.delete(
                f"/api/v1/assessments/{assessment.id}"
            ).status_code == 403
            assert api_client.put(
                f"/api/v1/assessments/{assessment.id}/questions",
                {"questions": []},
                format="json",
            ).status_code == 403
            for action in ("publish", "close", "archive", "duplicate"):
                assert api_client.post(
                    f"/api/v1/assessments/{assessment.id}/{action}",
                    {},
                    format="json",
                ).status_code == 403

    def test_demo_recruiter_read_only(self, api_client, demo_recruiter):
        from apps.companies.models import Company

        demo_company = Company.objects.create(
            owner=demo_recruiter, name="Demo Co"
        )
        assessment = Assessment.objects.create(
            company=demo_company, title="Demo Assessment"
        )
        api_client.force_authenticate(demo_recruiter)

        listing = api_client.get("/api/v1/assessments")
        assert listing.status_code == 200
        assert listing.json()["data"]["meta"]["total"] == 1
        detail = api_client.get(f"/api/v1/assessments/{assessment.id}")
        assert detail.status_code == 200
        assert detail.json()["data"]["id"] == str(assessment.id)

        assert api_client.post(
            "/api/v1/assessments", {"title": "No"}, format="json"
        ).status_code == 403
        assert api_client.patch(
            f"/api/v1/assessments/{assessment.id}",
            {"title": "No"},
            format="json",
        ).status_code == 403
        assert api_client.delete(
            f"/api/v1/assessments/{assessment.id}"
        ).status_code == 403
        assert api_client.put(
            f"/api/v1/assessments/{assessment.id}/questions",
            {"questions": []},
            format="json",
        ).status_code == 403
        for action in ("publish", "close", "archive", "duplicate"):
            assert api_client.post(
                f"/api/v1/assessments/{assessment.id}/{action}",
                {},
                format="json",
            ).status_code == 403

    def test_suspended_company_blocks_mutations_but_allows_reads(
        self, api_client, recruiter, company
    ):
        assessment = _create(api_client, recruiter)
        company.status = "suspended"
        company.save(update_fields=["status"])

        assert api_client.get("/api/v1/assessments").status_code == 200
        assert api_client.get(
            f"/api/v1/assessments/{assessment['id']}"
        ).status_code == 200

        responses = [
            api_client.post(
                "/api/v1/assessments", {"title": "Blocked"}, format="json"
            ),
            api_client.patch(
                f"/api/v1/assessments/{assessment['id']}",
                {"title": "Blocked"},
                format="json",
            ),
            api_client.delete(f"/api/v1/assessments/{assessment['id']}"),
            api_client.put(
                f"/api/v1/assessments/{assessment['id']}/questions",
                {"questions": []},
                format="json",
            ),
        ]
        for action in ("publish", "close", "archive", "duplicate"):
            responses.append(
                api_client.post(
                    f"/api/v1/assessments/{assessment['id']}/{action}",
                    {},
                    format="json",
                )
            )
        for response in responses:
            assert response.status_code == 403
            assert response.json()["message"] == (
                "Your company account is suspended. Contact support to make changes."
            )

    def test_other_company_resources_return_404(
        self, api_client, recruiter, other_recruiter, company, other_company,
        written_problem,
    ):
        assessment = _create(api_client, recruiter)
        foreign_assessment = Assessment.objects.create(
            company=other_company, title="Foreign"
        )
        foreign_problem = create_written_problem(other_company, title="Foreign Problem")

        api_client.force_authenticate(recruiter)
        assert api_client.get(
            f"/api/v1/assessments/{foreign_assessment.id}"
        ).status_code == 404
        assert api_client.patch(
            f"/api/v1/assessments/{foreign_assessment.id}",
            {"title": "Hack"},
            format="json",
        ).status_code == 404
        assert api_client.delete(
            f"/api/v1/assessments/{foreign_assessment.id}"
        ).status_code == 404
        assert api_client.put(
            f"/api/v1/assessments/{foreign_assessment.id}/questions",
            {"questions": []},
            format="json",
        ).status_code == 404
        for action in ("publish", "close", "archive", "duplicate"):
            assert api_client.post(
                f"/api/v1/assessments/{foreign_assessment.id}/{action}",
                {},
                format="json",
            ).status_code == 404

        response = api_client.put(
            f"/api/v1/assessments/{assessment['id']}/questions",
            {"questions": [{"problem_id": str(foreign_problem.id)}]},
            format="json",
        )
        assert response.status_code == 400
        assert "questions" in {e["field"] for e in response.json()["errors"]}

    def test_list_only_contains_own_company_assessments(
        self, api_client, recruiter, company, other_company
    ):
        own = _create(api_client, recruiter, {"title": "Own"})
        Assessment.objects.create(company=other_company, title="Foreign")
        response = api_client.get("/api/v1/assessments")
        assert response.status_code == 200
        assert response.json()["message"] == "Assessments retrieved."
        items = response.json()["data"]["items"]
        assert [item["id"] for item in items] == [own["id"]]


class TestAssessmentCrudAndList:
    def test_create_defaults_and_strict_input(self, api_client, recruiter):
        data = _create(api_client, recruiter, {"title": "  Screening  "})
        assert data["title"] == "Screening"
        assert data["status"] == "draft"
        assert data["duration_minutes"] == 60
        assert data["pass_mark"] == 0
        assert data["shuffle_questions"] is False
        assert data["shuffle_options"] is False
        assert data["question_count"] == 0
        assert data["total_points"] == 0
        assert data["questions"] == []
        assert set(data.keys()) == DETAIL_KEYS

        for field in ("id", "company", "status", "questions", "question_count"):
            response = api_client.post(
                "/api/v1/assessments",
                {"title": "Bad", field: "x"},
                format="json",
            )
            assert response.status_code == 400
            assert field in {e["field"] for e in response.json()["errors"]}

        response = api_client.post(
            "/api/v1/assessments",
            {"title": "Bad", "unknown": "x"},
            format="json",
        )
        assert response.status_code == 400
        assert "unknown" in {e["field"] for e in response.json()["errors"]}

        for payload in (
            {"title": ""},
            {"title": "x" * 201},
            {"title": "Ok", "duration_minutes": 0},
            {"title": "Ok", "duration_minutes": 1441},
            {"title": "Ok", "pass_mark": -1},
            {"title": "Ok", "pass_mark": 1_000_001},
        ):
            assert (
                api_client.post(
                    "/api/v1/assessments", payload, format="json"
                ).status_code
                == 400
            ), payload

    def test_create_long_instructions_preserved(self, api_client, recruiter):
        instructions = "Line one\n\nLine two"
        data = _create(
            api_client,
            recruiter,
            {"title": "Screening", "instructions": instructions},
        )
        assert data["instructions"] == instructions

    def test_update_draft_and_protected_fields(self, api_client, recruiter):
        assessment = _create(api_client, recruiter)
        response = _update(
            api_client,
            recruiter,
            assessment["id"],
            {
                "title": "Updated",
                "instructions": "New instructions",
                "duration_minutes": 90,
                "pass_mark": 40,
                "shuffle_questions": True,
                "shuffle_options": True,
            },
        )
        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert data["title"] == "Updated"
        assert data["duration_minutes"] == 90
        assert data["pass_mark"] == 40
        assert data["shuffle_questions"] is True
        assert data["shuffle_options"] is True
        assert response.json()["message"] == "Assessment updated."

        for field in ("status", "published_at", "deleted_at", "unknown"):
            response = _update(
                api_client, recruiter, assessment["id"], {field: "x"}
            )
            assert response.status_code == 400
            assert field in {e["field"] for e in response.json()["errors"]}

    def test_delete_draft_soft_deletes(self, api_client, recruiter):
        assessment = _create(api_client, recruiter)
        api_client.force_authenticate(recruiter)
        response = api_client.delete(f"/api/v1/assessments/{assessment['id']}")
        assert response.status_code == 200
        assert response.json()["message"] == "Assessment deleted."
        assert response.json()["data"] == {}
        stored = Assessment.all_objects.get(pk=assessment["id"])
        assert stored.deleted_at is not None
        assert api_client.get(
            f"/api/v1/assessments/{assessment['id']}"
        ).status_code == 404
        listing = api_client.get("/api/v1/assessments")
        assert listing.json()["data"]["meta"]["total"] == 0

    def test_list_contract_search_filter_sort_pagination(
        self, api_client, recruiter
    ):
        api_client.force_authenticate(recruiter)
        first = _create(
            api_client,
            recruiter,
            {
                "title": "Alpha Screening",
                "instructions": "Unique needle text",
                "duration_minutes": 30,
                "pass_mark": 10,
            },
        )
        second = _create(
            api_client,
            recruiter,
            {
                "title": "Beta Screening",
                "duration_minutes": 60,
                "pass_mark": 30,
            },
        )

        response = api_client.get(
            "/api/v1/assessments", {"search": "NEEDLE"}
        )
        assert response.status_code == 200
        assert response.json()["message"] == "Assessments retrieved."
        body = response.json()["data"]
        assert [item["id"] for item in body["items"]] == [first["id"]]
        assert body["meta"] == {
            "page": 1,
            "limit": 10,
            "total": 1,
            "totalPages": 1,
        }
        assert set(body["items"][0].keys()) == LIST_ITEM_KEYS

        assert [
            item["id"]
            for item in api_client.get(
                "/api/v1/assessments", {"search": "alpha"}
            ).json()["data"]["items"]
        ] == [first["id"]]

        for sort_by, expected in (
            ("title", [first["id"], second["id"]]),
            ("durationMinutes", [first["id"], second["id"]]),
            ("passMark", [first["id"], second["id"]]),
        ):
            response = api_client.get(
                "/api/v1/assessments",
                {"sortBy": sort_by, "order": "asc"},
            )
            assert [
                item["id"] for item in response.json()["data"]["items"]
            ] == expected, sort_by

        response = api_client.get(
            "/api/v1/assessments",
            {"sortBy": "title", "order": "desc"},
        )
        assert [
            item["id"] for item in response.json()["data"]["items"]
        ] == [second["id"], first["id"]]

        response = api_client.get("/api/v1/assessments", {"limit": 1, "page": 2})
        assert response.json()["data"]["meta"]["totalPages"] == 2
        assert len(response.json()["data"]["items"]) == 1

        response = api_client.get(
            "/api/v1/assessments", {"status": "published"}
        )
        assert response.json()["data"]["meta"]["total"] == 0

        for params in (
            {"unknown": "1"},
            {"status": "bogus"},
            {"sortBy": "bogus"},
            {"order": "sideways"},
            {"page": "0"},
            {"limit": "101"},
        ):
            response = api_client.get("/api/v1/assessments", params)
            assert response.status_code == 400, params

    def test_delete_non_draft_returns_409(
        self, api_client, recruiter, company, written_problem
    ):
        assessment = _create(api_client, recruiter)
        _publish(
            api_client,
            recruiter,
            assessment,
            [{"problem_id": str(written_problem.id)}],
        )
        api_client.force_authenticate(recruiter)
        response = api_client.delete(f"/api/v1/assessments/{assessment['id']}")
        assert response.status_code == 409


class TestAssessmentQuestions:
    def test_put_questions_sets_order_points_and_replaces(
        self, api_client, recruiter, company, coding_problem, written_problem
    ):
        assessment = _create(api_client, recruiter)
        response = _put_questions(
            api_client,
            recruiter,
            assessment["id"],
            [
                {"problem_id": str(coding_problem.id), "points": 150},
                {"problem_id": str(written_problem.id)},
            ],
        )
        assert response.status_code == 200, response.json()
        assert response.json()["message"] == "Assessment questions updated."
        data = response.json()["data"]
        assert data["question_count"] == 2
        assert data["total_points"] == 150 + written_problem.points
        questions = data["questions"]
        assert [q["order"] for q in questions] == [0, 1]
        assert [q["points"] for q in questions] == [150, written_problem.points]
        assert [q["source"] for q in questions] == ["live", "live"]
        assert questions[0]["problem"]["id"] == str(coding_problem.id)
        assert questions[0]["problem"]["title"] == coding_problem.title

        response = _put_questions(
            api_client,
            recruiter,
            assessment["id"],
            [{"problem_id": str(written_problem.id), "points": 75}],
        )
        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert data["question_count"] == 1
        assert data["total_points"] == 75
        assert data["questions"][0]["problem_id"] == str(written_problem.id)

        response = _put_questions(api_client, recruiter, assessment["id"], [])
        assert response.status_code == 200
        assert response.json()["data"]["question_count"] == 0

    def test_put_questions_validation(
        self, api_client, recruiter, company, coding_problem, written_problem
    ):
        assessment = _create(api_client, recruiter)
        deleted_problem = create_written_problem(company, title="Deleted")
        deleted_problem.delete()

        cases = [
            (
                [
                    {"problem_id": str(coding_problem.id)},
                    {"problem_id": str(coding_problem.id)},
                ],
                "questions",
            ),
            ([{"problem_id": str(recruiter.id)}], "questions"),
            (["not-an-object"], "questions"),
            ([{"problem_id": str(written_problem.id), "order": 0}], None),
            ([{"problem_id": str(written_problem.id), "points": 0}], None),
            ([{"problem_id": str(written_problem.id), "points": 1001}], None),
            (
                [{"problem_id": str(deleted_problem.id)}],
                "questions",
            ),
            ([{"problem_id": str(uuid.uuid4())}], "questions"),
        ]
        for questions, field in cases:
            response = _put_questions(
                api_client, recruiter, assessment["id"], questions
            )
            assert response.status_code == 400, (questions, response.json())
            if field:
                assert field in {e["field"] for e in response.json()["errors"]}

        too_many = [
            {"problem_id": str(uuid.uuid4())} for _ in range(101)
        ]
        response = _put_questions(api_client, recruiter, assessment["id"], too_many)
        assert response.status_code == 400

    def test_put_questions_is_atomic(self, api_client, recruiter, written_problem):
        assessment = _create(api_client, recruiter)
        first = _put_questions(
            api_client,
            recruiter,
            assessment["id"],
            [{"problem_id": str(written_problem.id)}],
        )
        assert first.status_code == 200
        response = _put_questions(
            api_client,
            recruiter,
            assessment["id"],
            [
                {"problem_id": str(written_problem.id)},
                {"problem_id": str(uuid.uuid4())},
            ],
        )
        assert response.status_code == 400
        detail = api_client.get(f"/api/v1/assessments/{assessment['id']}")
        assert detail.json()["data"]["question_count"] == 1
        assert detail.json()["data"]["questions"][0]["problem_id"] == str(
            written_problem.id
        )

    def test_put_questions_locked_after_publish(
        self, api_client, recruiter, written_problem
    ):
        assessment = _create(api_client, recruiter)
        _publish(
            api_client,
            recruiter,
            assessment,
            [{"problem_id": str(written_problem.id)}],
        )
        response = _put_questions(
            api_client,
            recruiter,
            assessment["id"],
            [{"problem_id": str(written_problem.id)}],
        )
        assert response.status_code == 409
        assert response.json()["message"] == "Only draft assessments can be edited."


class TestAssessmentStateMachine:
    def test_invalid_transitions_are_409(
        self, api_client, recruiter, written_problem
    ):
        assessment = _create(api_client, recruiter)
        api_client.force_authenticate(recruiter)
        assert _action(api_client, recruiter, assessment["id"], "close").status_code == 409
        assert _action(api_client, recruiter, assessment["id"], "archive").status_code == 409

        _publish(
            api_client,
            recruiter,
            assessment,
            [{"problem_id": str(written_problem.id)}],
        )
        assert _action(api_client, recruiter, assessment["id"], "publish").status_code == 409
        assert _action(api_client, recruiter, assessment["id"], "archive").status_code == 409
        assert _action(api_client, recruiter, assessment["id"], "duplicate").status_code == 201

        close = _action(api_client, recruiter, assessment["id"], "close")
        assert close.status_code == 200
        assert close.json()["message"] == "Assessment closed."
        assert close.json()["data"]["status"] == "closed"
        assert close.json()["data"]["closed_at"] is not None
        assert _action(api_client, recruiter, assessment["id"], "close").status_code == 409
        assert _action(api_client, recruiter, assessment["id"], "publish").status_code == 409

        archive = _action(api_client, recruiter, assessment["id"], "archive")
        assert archive.status_code == 200
        assert archive.json()["message"] == "Assessment archived."
        assert archive.json()["data"]["status"] == "archived"
        assert archive.json()["data"]["archived_at"] is not None

        for action in ("publish", "close", "archive"):
            assert _action(api_client, recruiter, assessment["id"], action).status_code == 409

    def test_patch_locked_after_publish(
        self, api_client, recruiter, written_problem
    ):
        assessment = _create(api_client, recruiter)
        _publish(
            api_client,
            recruiter,
            assessment,
            [{"problem_id": str(written_problem.id)}],
        )
        response = _update(api_client, recruiter, assessment["id"], {"title": "No"})
        assert response.status_code == 409
        assert response.json()["message"] == "Only draft assessments can be edited."

    def test_actions_reject_unexpected_body(
        self, api_client, recruiter
    ):
        assessment = _create(api_client, recruiter)
        api_client.force_authenticate(recruiter)
        response = api_client.post(
            f"/api/v1/assessments/{assessment['id']}/publish",
            {"unexpected": True},
            format="json",
        )
        assert response.status_code == 400
        assert "unexpected" in {e["field"] for e in response.json()["errors"]}
