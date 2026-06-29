from django.urls import path
from . import views
from .views import coordinator_dashboard

from django.conf import settings
from django.conf.urls.static import static
from core.views import save_subscription, service_worker 
from accounts.views import create_center_coordinator


urlpatterns = [

    path("sw.js", service_worker, name="service_worker"),

    # Landing page
    path(
        "",
        views.index,
        name="index"
    ),

    path(
        "course_type",
        views.create_course_type,
        name="create_course_type"
    ),

    path(
        "course",
        views.create_course,
        name="create_course"
    ),

    path(
        "create_batch",
        views.create_batch,
        name="create_batch"
    ),

    # =========================
    # DASHBOARDS
    # =========================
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

    # =========================
    # STUDENT MANAGEMENT BY ADMIN
    # =========================
    path(
        "student-management/student/<int:student_id>/edit/",
        views.edit_student_profile_admin,
        name="edit_student_profile_admin"
    ),

    path(
        "batch-student/<int:batch_student_id>/toggle-status/",
        views.toggle_batch_student_status,
        name="toggle_batch_student_status",
    ),

    path(
        "student-management/student/<int:student_id>/batch/<int:batch_student_id>/remove/",
        views.remove_student_from_batch_admin,
        name="remove_student_from_batch_admin"
    ),

    path(
        "student/<int:student_id>/link-batch/",
        views.admin_link_student_batch,
        name="admin_link_student_batch"
    ),

    # =========================
    # STUDENT PROFILE
    # =========================
    path(
        "student-dashboard/profile/edit/",
        views.edit_student_profile,
        name="edit_student_profile"
    ),

    # =========================
    # STUDENT APPROVALS
    # =========================
    path(
        "student-approvals/",
        views.admin_student_approvals,
        name="admin_student_approvals"
    ),

    # =========================
    # STUDENT ATTENDANCE
    # =========================
    path(
        "student-dashboard/batch/<int:batch_id>/attendance/",
        views.student_batch_attendance,
        name="student_batch_attendance"
    ),

    # =========================
    # APPROVED BATCHES
    # =========================
    path(
        "approved-batches/",
        views.admin_approved_batches,
        name="admin_approved_batches"
    ),

    path("batches/print/", views.admin_batches_print, name="admin_batches_print"),

    # =========================
    # BATCH APPROVALS
    # =========================
    path(
        "batch-approvals/",
        views.admin_batch_approvals,
        name="admin_batch_approvals"
    ),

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

    # =========================
    # STUDENT REGISTRATION APPROVALS
    # =========================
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

    # =========================
    # ATTENDANCE
    # =========================
    path(
        "batch/<int:batch_id>/take-attendance/",
        views.take_attendance_for_today,
        name="take_attendance_for_today"
    ),

    # =========================
    # CLASS SESSIONS
    # =========================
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

    # =========================
    # TEACHERS
    # =========================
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
        "batch/<int:batch_id>/archive/",
        views.archive_batch,
        name="archive_batch"
    ),

    path(
        "archived-batches/",
        views.archived_batches,
        name="archived_batches"
    ),

    path(
        "teacher/approved-batches/",
        views.teacher_approved_batches,
        name="teacher_approved_batches"
    ),

    path(
        "batch/<int:batch_id>/students/forms/print/",
        views.print_batch_student_forms,
        name="print_batch_student_forms"
    ),

    path(
        "unauthorized/",
        views.unauthorized,
        name="unauthorized"
    ),

    path(
        "centres/",
        views.centre_management,
        name="centre_management"
    ),

    path(
        "attendance/session/<int:session_id>/edit/",
        views.edit_attendance_session,
        name="edit_attendance_session"
    ),

    path("preview/otp-email/", views.preview_otp_email, name="preview_otp_email"),

    path(
        "teacher/pending-students/",
        views.pending_students_partial,
        name="pending_students_partial"
    ),

    path(
        "student-approvals/live/",
        views.live_student_approvals,
        name="live_student_approvals"
    ),

    path("push/subscribe/", save_subscription, name="push_subscribe"),

    path(
        "batches/<int:batch_id>/students/<int:student_id>/attendance/",
        views.batch_student_attendance_admin, 
        name="batch_student_attendance_admin"
    ),
    path(
        "course/<int:course_id>/toggle-status/",
        views.toggle_course_status,
        name="toggle_course_status"
    ),
    path(
        "centre/<int:centre_id>/toggle-status/",
        views.toggle_centre_status,
        name="toggle_centre_status"
    ),
    path("email/student/<int:student_id>/", views.compose_email_student, name="compose_email_student"),

    path("offline/", views.offline, name="offline"),

        
    path(
        "students/<int:student_id>/view/",
        views.view_student_profile,
        name="view_student_profile",
    ),
    path(
        "statistics/",
        views.statistics_dashboard,
        name="statistics_dashboard",
    ),

    path("teacher/profile/edit/", views.teacher_update_profile, name="teacher_update_profile"),
    path("teacher/profile/password/", views.teacher_change_password, name="teacher_change_password"),
    path("teacher/profile/password/otp/", views.teacher_send_password_otp, name="teacher_send_password_otp"),
    path(
        "coordinators/add/",
        create_center_coordinator,
        name="create_center_coordinator"
    ),
    path(
        "coordinator-dashboard/",
        views.coordinator_dashboard,
        name="coordinator_dashboard",
    ),
    path(
        "student/<int:batch_student_id>/hq-approve/",
        views.approve_hq_student,
        name="approve_hq_student",
    ),
    path(
        "student/<int:batch_student_id>/hq-disapprove/",
        views.disapprove_hq_student,
        name="disapprove_hq_student",
    ),

]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )