from django.contrib import admin
from .models import CourseType, Course


@admin.register(CourseType)
class CourseTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active")
    search_fields = ("name",)


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("name", "course_type", "is_active", "created_at")
    list_filter = ("course_type", "is_active")
    search_fields = ("name",)