from django.urls import path
from .views import admin_dashboard, teacher_dashboard, student_dashboard

urlpatterns = [
    path("admin-dashboard/", admin_dashboard, name="admin_dashboard"),
    path("teacher-dashboard/", teacher_dashboard, name="teacher_dashboard"),
    path("student-dashboard/", student_dashboard, name="student_dashboard"),
]