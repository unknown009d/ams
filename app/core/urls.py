from django.urls import path
from . import views
from .views import admin_dashboard, teacher_dashboard, student_dashboard, index, qr_generator

urlpatterns = [
    path("", index, name="index"),
    path("admin-dashboard/", views.admin_dashboard, name="admin_dashboard"),
    path("teacher-dashboard/", views.teacher_dashboard, name="teacher_dashboard"),
    path("student-dashboard/", views.student_dashboard, name="student_dashboard"),
    path("student-dashboard/batch/<int:batch_id>/attendance/", views.student_batch_attendance, name="student_batch_attendance"),

    path("batch/<int:batch_id>/approve/", views.approve_batch, name="approve_batch"),
    path("batch/<int:batch_id>/reject/", views.reject_batch, name="reject_batch"),
    path("student-dashboard/profile/edit/", views.edit_student_profile, name="edit_student_profile"),
      path('batch/<int:batch_id>/take-attendance/', views.take_attendance_for_today, name='take_attendance_for_today'),

    path(
        "student-registration/<int:batch_student_id>/approve/",
        views.approve_student_registration,
        name="approve_student_registration"
    ),
    path(
        "student-registration/<int:batch_student_id>/reject/",
        views.reject_student_registration,
        name="reject_student_registration"
    ),

    path(
        "batch/<int:batch_id>/sessions/create/",
        views.create_class_session,
        name="create_class_session"
    ),
    path(
        "batch/<int:batch_id>/sessions/",
        views.batch_sessions,
        name="batch_sessions"
    ),
    path(
        "session/<int:session_id>/attendance/",
        views.take_attendance_session,
        name="take_attendance_session"
    ),
    path(
    "session/<int:session_id>/delete/",
    views.delete_class_session,
    name="delete_class_session"
),
    path("qr/", qr_generator, name="qr_generator"),

]