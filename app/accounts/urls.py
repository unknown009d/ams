from django.urls import path
from .views import signin_view, signout_view, dashboard_redirect

urlpatterns = [
    path("signin/", signin_view, name="signin"),
    path("signout/", signout_view, name="signout"),
    path("dashboard-redirect/", dashboard_redirect, name="dashboard_redirect"),
]