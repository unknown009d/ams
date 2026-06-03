from django.urls import path
from . import views

urlpatterns = [

    # Batch registration links
    path(
        "activate/<int:batch_id>/",
        views.activate_batch_registration,
        name="activate_batch"
    ),

    path(
        "deactivate/<int:batch_id>/",
        views.deactivate_batch_registration,
        name="deactivate_batch"
    ),

    # Public registration
    path(
        "register/<uuid:token>/",
        views.student_email_otp_entry,
        name="student_email_otp_entry"
    ),

    path(
        "register/<uuid:token>/form/",
        views.student_registration_form,
        name="student_registration_form"
    ),

    # Manual registration
    path(
        "manual-register/<int:batch_id>/",
        views.manual_register_student,
        name="manual_register_student"
    ),

    path(
        "manual-register/<int:batch_id>/form/",
        views.manual_register_student_form,
        name="manual_register_student_form"
    ),

    path(
        "manual-add/<int:batch_id>/",
        views.manual_add_student_to_batch,
        name="manual_add_student_to_batch"
    ),

    # Student list
    path(
        "batch/<int:batch_id>/students/",
        views.batch_student_list,
        name="batch_student_list"
    ),

    # Admission form preview
    path(
        "batch/<int:batch_id>/student/<int:student_id>/admission-form/",
        views.student_admission_form,
        name="student_admission_form"
    ),

    # Print all forms
    path(
        "batch/<int:batch_id>/students/forms/print/",
        views.print_batch_student_forms,
        name="print_batch_student_forms"
    ),

    # Batch edit
    path(
        "batch/<int:batch_id>/edit/",
        views.edit_batch,
        name="edit_batch"
    ),

    # Edit student inside batch
    path(
        "batch/<int:batch_id>/student/<int:student_id>/edit/",
        views.edit_batch_student,
        name="edit_batch_student"
    ),

    # End batch
    path(
        "batch/<int:batch_id>/end/",
        views.end_batch,
        name="end_batch"
    ),

    # Attendance report
    path(
        "batch/<int:batch_id>/attendance-report/",
        views.batch_attendance_report,
        name="batch_attendance_report"
    ),

    # Attendance export
    path(
        "batch/<int:batch_id>/attendance-export/",
        views.export_attendance_report,
        name="export_attendance_report"
    ),
    
    path(
        "batch/<int:batch_id>/students/export-csv/",
        views.export_batch_students_csv,
        name="export_batch_students_csv",
    ),

    path(
        "batch/<int:batch_id>/students/export-sql/",
        views.export_batch_students_sql,
        name="export_batch_students_sql",
    ),

    path(
        "batch/<int:batch_id>/attendance/export-csv/",
        views.export_attendance_csv,
        name="export_attendance_csv",
    ),

    path(
        "batch/<int:batch_id>/attendance/export-xlsx/",
        views.export_attendance_xlsx,
        name="export_attendance_xlsx",
    ),

    path(
        "batch/<int:batch_id>/attendance-report-extended/",
        views.batch_attendance_report_detailed,
        name="batch_attendance_report_detailed"
    ),

    path(
        "ajax/check-aadhar/",
        views.check_aadhar_exists,
        name="check_aadhar_exists",
    ),

    path(
        "complete-profile/",
        views.complete_profile,
        name="complete_profile"
    ),

    path(
        "internal-media-auth",
        views.media_auth,
        name="media_auth"
    ),

    path(
        "batch/<int:batch_id>/email/",
        views.compose_email_batch,
        name="compose_email_batch"
    ),

]