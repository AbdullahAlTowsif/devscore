from django.urls import path

from .views import HealthView, UploadSignatureView

app_name = "core"

urlpatterns = [
    path("health", HealthView.as_view(), name="health"),
    path("uploads/signature", UploadSignatureView.as_view(), name="upload-signature"),
]
