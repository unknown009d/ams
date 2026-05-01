from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import get_user_model

from .forms import TeacherCreateForm
from .models import TeacherProfile

User = get_user_model()

@login_required
def teacher_create(request):
    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    if request.method == "POST":
        form = TeacherCreateForm(request.POST)

        if form.is_valid():
            full_name = form.cleaned_data["full_name"]
            email = form.cleaned_data["email"]
            password = form.cleaned_data["password"]
            employee_id = form.cleaned_data.get("employee_id")
            department = form.cleaned_data.get("department")

            if User.objects.filter(email=email).exists():
                messages.error(request, "A user with this email already exists.")
                return render(request, "teachers/teacher_create.html", {"form": form})

            if employee_id and TeacherProfile.objects.filter(employee_id=employee_id).exists():
                messages.error(request, "Employee ID already exists.")
                return render(request, "teachers/teacher_create.html", {"form": form})

            user = User.objects.create_user(
                email=email,
                password=password,
                full_name=full_name,
                role="teacher",
                is_active=True
            )

            TeacherProfile.objects.create(
                user=user,
                employee_id=employee_id,
                department=department
            )

            messages.success(request, "Teacher created successfully.")
            return redirect("admin_dashboard")
    else:
        form = TeacherCreateForm()

    return render(request, "teachers/teacher_create.html", {"form": form})