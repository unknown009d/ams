from django.urls import path
from .views import teacher_create

urlpatterns = [
    path("teachers/create/", teacher_create, name="teacher_create"),
]