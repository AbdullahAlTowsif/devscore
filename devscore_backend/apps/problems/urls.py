"""Problem bank URLs (no trailing slashes)."""

from django.urls import path

from .views import (
    ProblemDetailView,
    ProblemListCreateView,
    ProblemTestCaseCreateView,
    ProblemTestCaseDetailView,
    TagListView,
)

app_name = "problems"

urlpatterns = [
    path("problems", ProblemListCreateView.as_view(), name="problem-list"),
    path(
        "problems/<uuid:problem_id>",
        ProblemDetailView.as_view(),
        name="problem-detail",
    ),
    path(
        "problems/<uuid:problem_id>/test-cases",
        ProblemTestCaseCreateView.as_view(),
        name="problem-test-case-create",
    ),
    path(
        "problems/<uuid:problem_id>/test-cases/<uuid:case_id>",
        ProblemTestCaseDetailView.as_view(),
        name="problem-test-case-detail",
    ),
    path("tags", TagListView.as_view(), name="tag-list"),
]
