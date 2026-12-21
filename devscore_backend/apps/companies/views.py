"""Recruiter company self-service endpoint."""

from __future__ import annotations

from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsNotDemo
from apps.core.permissions import IsRecruiterSelf

from .selectors import get_or_create_company_for_owner
from .serializers import CompanyProfileSerializer, CompanyProfileUpdateSerializer
from .services import serialize_company_profile, update_company_profile


def _envelope(data: Any, message: str) -> Response:
    return Response({"success": True, "message": message, "data": data})


class CompanyMeView(APIView):
    permission_classes = [IsAuthenticated, IsRecruiterSelf]

    def get_permissions(self):
        permissions = [permission() for permission in self.permission_classes]
        if self.request.method not in SAFE_METHODS:
            permissions.append(IsNotDemo())
        return permissions

    @extend_schema(responses={200: CompanyProfileSerializer})
    def get(self, request: Request) -> Response:
        company = get_or_create_company_for_owner(request.user)
        response = _envelope(
            serialize_company_profile(company),
            "Company profile retrieved.",
        )
        response["Cache-Control"] = "no-store"
        return response

    @extend_schema(
        request=CompanyProfileUpdateSerializer,
        responses={200: CompanyProfileSerializer},
    )
    def patch(self, request: Request) -> Response:
        company = get_or_create_company_for_owner(request.user)
        serializer = CompanyProfileUpdateSerializer(
            data=request.data,
            partial=True,
            context={"company": company},
        )
        serializer.is_valid(raise_exception=True)
        data = update_company_profile(
            request.user,
            company,
            serializer.validated_data,
        )
        response = _envelope(
            CompanyProfileSerializer(data).data,
            "Company profile updated.",
        )
        response["Cache-Control"] = "no-store"
        return response
