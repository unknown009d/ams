from django.urls import path
from . import views


urlpatterns = [

    # Landing page
    path(
        "",
        views.index,
        name="index"
    ),

    # Dashboards
    path(
        "admin-dashboard/",
        views.admin_dashboard,
        name="admin_dashboard"
    ),

    path(
        "teacher-dashboard/",
        views.teacher_dashboard,
        name="teacher_dashboard"
    ),

    path(
        "student-dashboard/",
        views.student_dashboard,
        name="student_dashboard"
    ),
    path(
         "admin/student/<int:student_id>/edit/",
         views.edit_student_profile_admin,
         name="edit_student_profile_admin"
    ),

    # Student profile
    path(
        "student-dashboard/profile/edit/",
        views.edit_student_profile,
        name="edit_student_profile"
    ),
    path(
        "admin/student/<int:student_id>/edit/",
        views.edit_student_profile_admin,
        name="edit_student_profile_admin"
   ),
    path(
        "student-approvals/",
        views.admin_student_approvals,
        name="admin_student_approvals"
    ),

    path(
        "student/<int:student_id>/link-batch/",
        views.admin_link_student_batch,
        name="admin_link_student_batch"
    ),
    

    # Student attendance
    path(
        "student-dashboard/batch/<int:batch_id>/attendance/",
        views.student_batch_attendance,
        name="student_batch_attendance"
    ),
    path(
    "approved-batches/",
    views.admin_approved_batches,
    name="admin_approved_batches"
),

    # Admin notifications / approval pages
    path(
        "batch-approvals/",
        views.admin_batch_approvals,
        name="admin_batch_approvals"
    ),

    # Batch approval actions
    path(
        "batch/<int:batch_id>/approve/",
        views.approve_batch,
        name="approve_batch"
    ),

    path(
        "batch/<int:batch_id>/reject/",
        views.reject_batch,
        name="reject_batch"
    ),

    # Student registration approval actions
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

    # Attendance for today
    path(
        "batch/<int:batch_id>/take-attendance/",
        views.take_attendance_for_today,
        name="take_attendance_for_today"
    ),

    # Class sessions
    path(
        "batch/<int:batch_id>/sessions/",
        views.batch_sessions,
        name="batch_sessions"
    ),

    path(
        "batch/<int:batch_id>/sessions/create/",
        views.create_class_session,
        name="create_class_session"
    ),

    # Session attendance
    path(
        "session/<int:session_id>/attendance/",
        views.take_attendance_session,
        name="take_attendance_session"
    ),

    # Delete session
    path(
        "session/<int:session_id>/delete/",
        views.delete_class_session,
        name="delete_class_session"
    ),
    path(
        "admin-teachers/",
        views.admin_teachers,
        name="admin_teachers"
    ),

    path(
        "admin-teachers/<int:teacher_id>/",
        views.admin_teacher_detail,
        name="admin_teacher_detail"
    ),
    path(
        "admin-teachers/<int:teacher_id>/",
        views.admin_teacher_detail,
        name="admin_teacher_detail"
    ),

]