from django.contrib.auth import logout
from django.shortcuts import render, redirect
from .models import User


def signin_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard_redirect")

    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()

        if not email:
            return render(
                request,
                "accounts/signin.html",
                {"error": "Please enter your email address."},
            )

        request.session["entry_email"] = email

        if User.objects.filter(email=email).exists():
            return render(
                request,
                "accounts/auto_send_code.html",
                {"email": email},
            )
        else:
            return redirect("student_signup")

    return render(request, "accounts/signin.html")


def signout_view(request):
    logout(request)
    return redirect("signin")


def dashboard_redirect(request):
    if not request.user.is_authenticated:
        return redirect("signin")

    if request.user.role == "admin":
        return redirect("admin_dashboard")
    elif request.user.role == "teacher":
        return redirect("teacher_dashboard")
    elif request.user.role == "student":
        return redirect("student_dashboard")

    return redirect("signin")