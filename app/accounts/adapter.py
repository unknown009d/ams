# accounts/adapter.py
from allauth.account.adapter import DefaultAccountAdapter
from django.urls import reverse

class MyAccountAdapter(DefaultAccountAdapter):
    def get_login_redirect_url(self, request):
        user = request.user
        if user.role == "admin":
            return reverse("admin_dashboard")
        if user.role == "teacher":
            return reverse("teacher_dashboard")
        if user.role == "student":
            return reverse("student_dashboard")
        return reverse("account_login")