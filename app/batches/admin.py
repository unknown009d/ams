from django.contrib import admin
from .models import Batch, BatchRegistrationLink, BatchStudent


@admin.register(Batch)
class BatchAdmin(admin.ModelAdmin):
    list_display = ("name", "course", "assigned_teacher", "created_at", "updated_at")
    search_fields = ("name", "course__name")
    list_filter = ("course", "assigned_teacher")


@admin.register(BatchRegistrationLink)
class BatchRegistrationLinkAdmin(admin.ModelAdmin):
    list_display = ("batch", "token", "is_active", "created_at", "deactivated_at")
    list_filter = ("is_active",)


@admin.register(BatchStudent)
class BatchStudentAdmin(admin.ModelAdmin):
    list_display = ("batch", "student", "created_at")
    search_fields = ("batch__name", "student__user__full_name", "student__user__email")