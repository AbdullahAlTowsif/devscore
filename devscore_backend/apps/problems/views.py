"""Thin recruiter problem-bank API views."""

from __future__ import annotations

from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsNotDemo
from apps.companies.selectors import get_or_create_company_for_owner
from apps.core.pagination import StandardPagination
from apps.core.permissions import IsRecruiterSelf

from .selectors import (
    get_problem_for_company,
    get_test_case_for_problem,
    list_problems_for_company,
    list_tags,
)
from .serializers import (
    ProblemCreateSerializer,
    ProblemDetailSerializer,
    ProblemListItemSerializer,
    ProblemListQuerySerializer,
    ProblemUpdateSerializer,
    TagSerializer,
    TestCaseInputSerializer,
    TestCaseSerializer,
    TestCaseUpdateInputSerializer,
)
from .services import (
    add_test_case,
    create_problem,
    delete_problem,
    delete_test_case,
    ensure_company_active,
    serialize_problem_detail,
    serialize_problem_list_item,
    update_problem,
    update_test_case,
)


def _envelope(
    data: Any,
    message: str,
    status_code: int = status.HTTP_200_OK,
) -> Response:
    return Response(
        {"success": True, "message": message, "data": data},
        status=status_code,
    )


def _no_store(response: Response) -> Response:
    response["Cache-Control"] = "no-store"
    return response


def _validated_list_query(request: Request) -> dict[str, Any]:
    allowed = set(ProblemListQuerySerializer().fields.keys())
    unknown_errors = {
        key: ["Unknown query parameter."]
        for key in request.query_params
        if key not in allowed
    }
    if unknown_errors:
        raise ValidationError(unknown_errors)
    serializer = ProblemListQuerySerializer(data=request.query_params)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class RecruiterProblemView(APIView):
    """Recruiter-only endpoints with demo mutations blocked."""

    permission_classes = [IsAuthenticated, IsRecruiterSelf]

    def get_permissions(self):
        permissions = [permission() for permission in self.permission_classes]
        if self.request.method not in SAFE_METHODS:
            permissions.append(IsNotDemo())
        return permissions


class ProblemListCreateView(RecruiterProblemView):
    @extend_schema(responses={200: ProblemListItemSerializer(many=True)})
    def get(self, request: Request) -> Response:
        filters = _validated_list_query(request)
        company = get_or_create_company_for_owner(request.user)
        queryset = list_problems_for_company(company, filters)
        pagination = StandardPagination()
        page = pagination.paginate_queryset(queryset, request, view=self)
        items = [serialize_problem_list_item(problem) for problem in page]
        return _no_store(pagination.get_paginated_response(items))

    @extend_schema(
        request=ProblemCreateSerializer,
        responses={201: ProblemDetailSerializer},
    )
    def post(self, request: Request) -> Response:
        company = get_or_create_company_for_owner(request.user)
        ensure_company_active(company)
        serializer = ProblemCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        detail = create_problem(request.user, company, serializer.validated_data)
        return _no_store(
            _envelope(detail, "Problem created.", status.HTTP_201_CREATED)
        )


class ProblemDetailView(RecruiterProblemView):
    @extend_schema(responses={200: ProblemDetailSerializer})
    def get(self, request: Request, problem_id: Any) -> Response:
        company = get_or_create_company_for_owner(request.user)
        problem = get_problem_for_company(company, problem_id)
        detail = serialize_problem_detail(problem)
        return _no_store(_envelope(detail, "Problem retrieved."))

    @extend_schema(
        request=ProblemUpdateSerializer,
        responses={200: ProblemDetailSerializer},
    )
    def patch(self, request: Request, problem_id: Any) -> Response:
        company = get_or_create_company_for_owner(request.user)
        ensure_company_active(company)
        problem = get_problem_for_company(company, problem_id)
        serializer = ProblemUpdateSerializer(
            data=request.data,
            partial=True,
            context={"problem": problem},
        )
        serializer.is_valid(raise_exception=True)
        detail = update_problem(
            request.user,
            company,
            problem,
            serializer.validated_data,
        )
        return _no_store(_envelope(detail, "Problem updated."))

    @extend_schema(responses={200: dict})
    def delete(self, request: Request, problem_id: Any) -> Response:
        company = get_or_create_company_for_owner(request.user)
        ensure_company_active(company)
        problem = get_problem_for_company(company, problem_id)
        delete_problem(request.user, company, problem)
        return _no_store(_envelope({}, "Problem deleted."))


class ProblemTestCaseCreateView(RecruiterProblemView):
    @extend_schema(
        request=TestCaseInputSerializer,
        responses={201: TestCaseSerializer},
    )
    def post(self, request: Request, problem_id: Any) -> Response:
        company = get_or_create_company_for_owner(request.user)
        ensure_company_active(company)
        problem = get_problem_for_company(company, problem_id)
        serializer = TestCaseInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        test_case = add_test_case(
            request.user,
            company,
            problem,
            serializer.validated_data,
        )
        return _no_store(
            _envelope(test_case, "Test case created.", status.HTTP_201_CREATED)
        )


class ProblemTestCaseDetailView(RecruiterProblemView):
    @extend_schema(
        request=TestCaseUpdateInputSerializer,
        responses={200: TestCaseSerializer},
    )
    def patch(
        self,
        request: Request,
        problem_id: Any,
        case_id: Any,
    ) -> Response:
        company = get_or_create_company_for_owner(request.user)
        ensure_company_active(company)
        problem = get_problem_for_company(company, problem_id)
        test_case = get_test_case_for_problem(problem, case_id)
        serializer = TestCaseUpdateInputSerializer(
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        updated = update_test_case(
            request.user,
            company,
            problem,
            test_case,
            serializer.validated_data,
        )
        return _no_store(_envelope(updated, "Test case updated."))

    @extend_schema(responses={200: dict})
    def delete(
        self,
        request: Request,
        problem_id: Any,
        case_id: Any,
    ) -> Response:
        company = get_or_create_company_for_owner(request.user)
        ensure_company_active(company)
        problem = get_problem_for_company(company, problem_id)
        test_case = get_test_case_for_problem(problem, case_id)
        delete_test_case(request.user, company, problem, test_case)
        return _no_store(_envelope({}, "Test case deleted."))


class TagListView(RecruiterProblemView):
    @extend_schema(responses={200: TagSerializer(many=True)})
    def get(self, request: Request) -> Response:
        tags = [
            {"id": tag.id, "name": tag.name}
            for tag in list_tags()
        ]
        return _no_store(
            _envelope(TagSerializer(tags, many=True).data, "Tags retrieved.")
        )
