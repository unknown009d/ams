from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction, IntegrityError
from django.urls import reverse
from django.utils.crypto import get_random_string
from core.utils.email import send_html_email

from .forms import TeacherCreateForm
from .models import TeacherProfile

User = get_user_model()

SAFE_CHARS = (
    "ABCDEFGHJKLMNPQRSTUVWXYZ"
    "abcdefghijkmnpqrstuvwxyz"
    "23456789"
)

@login_required
def teacher_create(request):
    if request.user.role == ["admin","center_coordinator"]:
        return render(request, "core/unauthorized.html", status=403)

    if request.method == "POST":
        form = TeacherCreateForm(request.POST)

        if form.is_valid():
            full_name   = form.cleaned_data["full_name"]
            email       = form.cleaned_data["email"].strip().lower()
            employee_id = form.cleaned_data.get("employee_id") or None
            department  = form.cleaned_data.get("department", "")

            if User.objects.filter(email__iexact=email).exists():
                messages.error(request, "A user with this email already exists.")
                return render(request, "teachers/teacher_create.html", {"form": form})

            if employee_id and TeacherProfile.objects.filter(employee_id=employee_id).exists():
                messages.error(request, "Employee ID already exists.")
                return render(request, "teachers/teacher_create.html", {"form": form})

            temporary_password = get_random_string(12, SAFE_CHARS)

            try:
                with transaction.atomic():
                    user = User.objects.create_user(
                        email=email,
                        password=temporary_password,
                        full_name=full_name,
                        role="teacher",
                        is_active=True,
                    )
                    TeacherProfile.objects.create(
                        user=user,
                        employee_id=employee_id,
                        department=department,
                    )
            except IntegrityError:
                messages.error(request, "Could not create teacher. Email or Employee ID may already be in use.")
                return render(request, "teachers/teacher_create.html", {"form": form})

            try:
                send_html_email(
                    subject="Your Teacher Account | AMS NIELIT Agartala",
                    template="emails/teacher_account_created.html",
                    context={
                        "full_name": full_name,
                        "email": email,
                        "temporary_password": temporary_password,
                        "login_url": request.build_absolute_uri(reverse("signin")),
                    },
                    recipient=email,
                    fail_silently=False,
                )
                messages.success(request, "Teacher created. Login details have been emailed.")
            except Exception:
                messages.warning(
                    request,
                    f"Teacher created, but the credentials email failed to send. "
                    f"Temporary password: {temporary_password} — share it securely "
                    f"and ask them to reset it after first login.",
                )

            return redirect("admin_dashboard")

        messages.error(request, "Please correct the errors below.")
    else:
        form = TeacherCreateForm()

    return render(request, "teachers/teacher_create.html", {"form": form})