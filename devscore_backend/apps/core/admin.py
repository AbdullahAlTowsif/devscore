from django.contrib import admin

from .models import UploadIntent


@admin.register(UploadIntent)
class UploadIntentAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "purpose",
        "resource_type",
        "delivery_type",
        "expires_at",
        "consumed_at",
        "created_at",
    )
    list_filter = ("purpose", "resource_type", "delivery_type")
    search_fields = ("user__email", "public_id", "original_filename")
    readonly_fields = ("id", "public_id", "created_at", "updated_at")
