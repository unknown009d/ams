from django.urls import path
from . import views

urlpatterns = [
    path("signin/", views.signin_view, name="signin"),
    path("signout/", views.signout_view, name="signout"),
    path("dashboard-redirect/", views.dashboard_redirect, name="dashboard_redirect"),
]