from django.urls import path
from . import views

urlpatterns = [
    path("login/", views.signin_view, name="signin"),
    path("signout/", views.signout_view, name="signout"),
    path("dashboard-redirect/", views.dashboard_redirect, name="dashboard_redirect"),
    path(
        "coordinators/add/",
        views.create_center_coordinator,
        name="create_center_coordinator"
    ),
    path("check-email/", views.check_email, name="check_email")
]