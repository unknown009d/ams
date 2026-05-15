from django.contrib import admin
from .models import Batch, BatchRegistrationLink, BatchStudent
from .models import Centre


@admin.register(Batch)
class BatchAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "centre",
        "course",
        "assigned_teacher",
        "is_approved",
        "created_at",
        "updated_at"
    )

    search_fields = (
        "name",
        "course__name",
        "centre__centre_name",
        "centre__centre_code"
    )

    list_filter = (
        "centre",
        "course",
        "assigned_teacher",
        "is_approved"
    )

@admin.register(BatchRegistrationLink)
class BatchRegistrationLinkAdmin(admin.ModelAdmin):
    list_display = ("batch", "token", "is_active", "created_at", "deactivated_at")
    list_filter = ("is_active",)


@admin.register(BatchStudent)
class BatchStudentAdmin(admin.ModelAdmin):
    list_display = ("batch", "student", "created_at")
    search_fields = ("batch__name", "student__user__full_name", "student__user__email")
@admin.register(Centre)
class CentreAdmin(admin.ModelAdmin):
    list_display = (
        "centre_name",
        "centre_code",
        "is_active",
    )

    search_fields = (
        "centre_name",
        "centre_code",
    )