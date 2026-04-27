from django.urls import path
from . import views

urlpatterns = [
    path("activate/<int:batch_id>/", views.activate_batch_registration, name="activate_batch"),
    path("deactivate/<int:batch_id>/", views.deactivate_batch_registration, name="deactivate_batch"),
    path("register/<uuid:token>/", views.register_with_batch_link, name="register_with_batch_link"),
]