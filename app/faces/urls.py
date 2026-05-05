from django.urls import path

from . import views

app_name = "faces"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("save/", views.face_save_page, name="save"),
    path("recognize/", views.face_recognize_page, name="recognize"),
    path("students/", views.student_list, name="students"),
    path("students/<int:pk>/delete/", views.delete_student, name="delete_student"),

    # JSON endpoints
    path("api/save/", views.api_save, name="api_save"),
    path("api/recognize/", views.api_recognize, name="api_recognize"),
    path("api/students/lookup/", views.api_lookup_student, name="api_lookup_student"),
]
