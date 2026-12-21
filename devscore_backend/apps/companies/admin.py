from django.contrib import admin

from .models import Company


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "credit_balance", "status", "created_at")
    list_filter = ("status", "size")
    search_fields = ("name", "owner__email")
    readonly_fields = ("id", "created_at", "updated_at")
