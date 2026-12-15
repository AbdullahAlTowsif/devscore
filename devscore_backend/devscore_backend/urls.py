"""Root URL configuration for DevScore."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("devscore_backend.api_urls")),
]
