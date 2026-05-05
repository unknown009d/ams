from django.contrib import admin
from django.utils.html import format_html

from .models import FaceEncoding, RecognitionLog, Student


class FaceEncodingInline(admin.TabularInline):
    model = FaceEncoding
    extra = 0
    readonly_fields = ("angle", "thumbnail", "created_at")
    fields = ("angle", "thumbnail", "created_at")
    can_delete = True

    def thumbnail(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="height:60px;border-radius:6px;" />', obj.image.url
            )
        return "—"

    thumbnail.short_description = "Preview"


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("name", "student_id", "class_name", "angles_saved", "created_at")
    list_filter = ("class_name", "created_at")
    search_fields = ("name", "student_id", "external_ref")
    inlines = [FaceEncodingInline]

    def angles_saved(self, obj):
        return f"{obj.encodings.count()} / 3"


@admin.register(RecognitionLog)
class RecognitionLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "faces_detected", "faces_recognized", "thumbnail")
    list_filter = ("created_at",)
    readonly_fields = ("created_at", "faces_detected", "faces_recognized", "students", "thumbnail")

    def thumbnail(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="height:80px;border-radius:6px;" />', obj.image.url
            )
        return "—"

    thumbnail.short_description = "Capture"
