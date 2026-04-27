from django.urls import path
from .views import student_signup

urlpatterns = [
    path("signup/", student_signup, name="student_signup"),
]