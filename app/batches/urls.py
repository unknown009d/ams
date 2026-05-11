from django.urls import path
from . import views

urlpatterns = [
    path("activate/<int:batch_id>/", views.activate_batch_registration, name="activate_batch"),
    path("deactivate/<int:batch_id>/", views.deactivate_batch_registration, name="deactivate_batch"),

    path("register/<uuid:token>/", views.student_email_otp_entry, name="student_email_otp_entry"),
    path("register/<uuid:token>/form/", views.student_registration_form, name="student_registration_form"),

    path("manual-register/<int:batch_id>/", views.manual_register_student, name="manual_register_student"),
    path("manual-register/<int:batch_id>/form/", views.manual_register_student_form, name="manual_register_student_form"),

    path("manual-add/<int:batch_id>/", views.manual_add_student_to_batch, name="manual_add_student_to_batch"),

    path("batch/<int:batch_id>/students/", views.batch_student_list, name="batch_student_list"),
        path(
        "batch/<int:batch_id>/edit/",
        views.edit_batch,
        name="edit_batch"
    ),
    path(
        "batch/<int:batch_id>/student/<int:student_id>/edit/",
        views.edit_batch_student,
        name="edit_batch_student"
    ),

    path(
        "batch/<int:batch_id>/end/",
        views.end_batch,
        name="end_batch"
    ),
]