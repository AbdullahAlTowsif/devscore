"""Thin recruiter assessment API views."""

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
from apps.companies.services import ensure_company_active
from apps.core.pagination import StandardPagination
from apps.core.permissions import IsRecruiterSelf
from apps.core.throttling import get_client_ip

from .selectors import (
    get_assessment_for_company,
    list_assessments_for_company,
)
from .serializers import (
    AssessmentCreateSerializer,
    AssessmentDetailSerializer,
    AssessmentListItemSerializer,
    AssessmentListQuerySerializer,
    AssessmentQuestionsPutSerializer,
    AssessmentUpdateSerializer,
)
from .services import (
    archive_assessment,
    close_assessment,
    create_assessment,
    delete_assessment,
    duplicate_assessment,
    publish_assessment,
    serialize_assessment_detail,
    serialize_assessment_list_item,
    set_assessment_questions,
    update_assessment,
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
    allowed = set(AssessmentListQuerySerializer().fields.keys())
    unknown_errors = {
        key: ["Unknown query parameter."]
        for key in request.query_params
        if key not in allowed
    }
    if unknown_errors:
        raise ValidationError(unknown_errors)
    serializer = AssessmentListQuerySerializer(data=request.query_params)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def _reject_unexpected_body(request: Request) -> None:
    data = request.data
    if isinstance(data, dict):
        if not data:
            return
        raise ValidationError({key: ["Unknown field."] for key in data})
    if data in (None, ""):
        return
    raise ValidationError(
        {"non_field_errors": ["This endpoint does not accept a request body."]}
    )


class RecruiterAssessmentView(APIView):
    """Recruiter-only endpoints with demo mutations blocked."""

    permission_classes = [IsAuthenticated, IsRecruiterSelf]

    def get_permissions(self):
        permissions = [permission() for permission in self.permission_classes]
        if self.request.method not in SAFE_METHODS:
            permissions.append(IsNotDemo())
        return permissions


class AssessmentListCreateView(RecruiterAssessmentView):
    @extend_schema(responses={200: AssessmentListItemSerializer(many=True)})
    def get(self, request: Request) -> Response:
        filters = _validated_list_query(request)
        company = get_or_create_company_for_owner(request.user)
        queryset = list_assessments_for_company(company, filters)
        pagination = StandardPagination()
        page = pagination.paginate_queryset(queryset, request, view=self)
        items = [serialize_assessment_list_item(item) for item in page]
        response = pagination.get_paginated_response(items)
        response.data["message"] = "Assessments retrieved."
        return _no_store(response)

    @extend_schema(
        request=AssessmentCreateSerializer,
        responses={201: AssessmentDetailSerializer},
    )
    def post(self, request: Request) -> Response:
        company = get_or_create_company_for_owner(request.user)
        ensure_company_active(company)
        serializer = AssessmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        detail = create_assessment(
            request.user,
            company,
            serializer.validated_data,
            ip=get_client_ip(request),
        )
        return _no_store(
            _envelope(detail, "Assessment created.", status.HTTP_201_CREATED)
        )


class AssessmentDetailView(RecruiterAssessmentView):
    @extend_schema(responses={200: AssessmentDetailSerializer})
    def get(self, request: Request, assessment_id: Any) -> Response:
        company = get_or_create_company_for_owner(request.user)
        assessment = get_assessment_for_company(company, assessment_id)
        detail = serialize_assessment_detail(assessment)
        return _no_store(_envelope(detail, "Assessment retrieved."))

    @extend_schema(
        request=AssessmentUpdateSerializer,
        responses={200: AssessmentDetailSerializer},
    )
    def patch(self, request: Request, assessment_id: Any) -> Response:
        company = get_or_create_company_for_owner(request.user)
        ensure_company_active(company)
        assessment = get_assessment_for_company(company, assessment_id)
        serializer = AssessmentUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        detail = update_assessment(
            request.user,
            company,
            assessment,
            serializer.validated_data,
            ip=get_client_ip(request),
        )
        return _no_store(_envelope(detail, "Assessment updated."))

    @extend_schema(responses={200: dict})
    def delete(self, request: Request, assessment_id: Any) -> Response:
        company = get_or_create_company_for_owner(request.user)
        ensure_company_active(company)
        assessment = get_assessment_for_company(company, assessment_id)
        delete_assessment(
            request.user,
            company,
            assessment,
            ip=get_client_ip(request),
        )
        return _no_store(_envelope({}, "Assessment deleted."))


class AssessmentQuestionsView(RecruiterAssessmentView):
    @extend_schema(
        request=AssessmentQuestionsPutSerializer,
        responses={200: AssessmentDetailSerializer},
    )
    def put(self, request: Request, assessment_id: Any) -> Response:
        company = get_or_create_company_for_owner(request.user)
        ensure_company_active(company)
        assessment = get_assessment_for_company(company, assessment_id)
        serializer = AssessmentQuestionsPutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        detail = set_assessment_questions(
            request.user,
            company,
            assessment,
            serializer.validated_data["questions"],
            ip=get_client_ip(request),
        )
        return _no_store(_envelope(detail, "Assessment questions updated."))


class AssessmentPublishView(RecruiterAssessmentView):
    @extend_schema(request=None, responses={200: AssessmentDetailSerializer})
    def post(self, request: Request, assessment_id: Any) -> Response:
        company = get_or_create_company_for_owner(request.user)
        ensure_company_active(company)
        assessment = get_assessment_for_company(company, assessment_id)
        _reject_unexpected_body(request)
        detail = publish_assessment(
            request.user,
            company,
            assessment,
            ip=get_client_ip(request),
        )
        return _no_store(_envelope(detail, "Assessment published."))


class AssessmentCloseView(RecruiterAssessmentView):
    @extend_schema(request=None, responses={200: AssessmentDetailSerializer})
    def post(self, request: Request, assessment_id: Any) -> Response:
        company = get_or_create_company_for_owner(request.user)
        ensure_company_active(company)
        assessment = get_assessment_for_company(company, assessment_id)
        _reject_unexpected_body(request)
        detail = close_assessment(
            request.user,
            company,
            assessment,
            ip=get_client_ip(request),
        )
        return _no_store(_envelope(detail, "Assessment closed."))


class AssessmentArchiveView(RecruiterAssessmentView):
    @extend_schema(request=None, responses={200: AssessmentDetailSerializer})
    def post(self, request: Request, assessment_id: Any) -> Response:
        company = get_or_create_company_for_owner(request.user)
        ensure_company_active(company)
        assessment = get_assessment_for_company(company, assessment_id)
        _reject_unexpected_body(request)
        detail = archive_assessment(
            request.user,
            company,
            assessment,
            ip=get_client_ip(request),
        )
        return _no_store(_envelope(detail, "Assessment archived."))


class AssessmentDuplicateView(RecruiterAssessmentView):
    @extend_schema(request=None, responses={201: AssessmentDetailSerializer})
    def post(self, request: Request, assessment_id: Any) -> Response:
        company = get_or_create_company_for_owner(request.user)
        ensure_company_active(company)
        assessment = get_assessment_for_company(company, assessment_id)
        _reject_unexpected_body(request)
        detail = duplicate_assessment(
            request.user,
            company,
            assessment,
            ip=get_client_ip(request),
        )
        return _no_store(
            _envelope(detail, "Assessment duplicated.", status.HTTP_201_CREATED)
        )
