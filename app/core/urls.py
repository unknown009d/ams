from django.urls import path
from .views import admin_dashboard, teacher_dashboard, student_dashboard, index

urlpatterns = [
    path("", index, name="index"),
    path("admin-dashboard/", admin_dashboard, name="admin_dashboard"),
    path("teacher-dashboard/", teacher_dashboard, name="teacher_dashboard"),
    path("student-dashboard/", student_dashboard, name="student_dashboard"),
]