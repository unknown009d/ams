from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.http import HttpResponseForbidden

from teachers.models import TeacherProfile
from batches.models import Batch


@login_required
def admin_dashboard(request):
    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    from batches.forms import BatchCreateForm

    if request.method == "POST":
        form = BatchCreateForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Batch created successfully.")
            return redirect("admin_dashboard")
    else:
        form = BatchCreateForm()

    batches = Batch.objects.select_related("assigned_teacher__user").prefetch_related("registration_links").order_by("name")
    teachers = TeacherProfile.objects.select_related("user").prefetch_related("batches").all()

    for batch in batches:
        batch.active_link = batch.registration_links.filter(is_active=True).first()

    context = {
        "form": form,
        "teachers": teachers,
        "batches": batches,
    }
    return render(request, "core/admin_dashboard.html", context)


@login_required
def teacher_dashboard(request):
    if request.user.role != "teacher":
        return render(request, "core/unauthorized.html", status=403)

    teacher_profile = TeacherProfile.objects.select_related("user").filter(user=request.user).first()

    assigned_batches = Batch.objects.none()
    if teacher_profile:
        assigned_batches = (
            Batch.objects
            .filter(assigned_teacher=teacher_profile)
            .select_related("assigned_teacher__user")
            .prefetch_related("registration_links")
            .order_by("name")
        )

    for batch in assigned_batches:
        batch.active_link = batch.registration_links.filter(is_active=True).first()

    context = {
        "teacher_profile": teacher_profile,
        "assigned_batches": assigned_batches,
    }
    return render(request, "core/teacher_dashboard.html", context)


@login_required
def student_dashboard(request):
    if request.user.role != "student":
        return render(request, "core/unauthorized.html", status=403)

    return render(request, "core/student_dashboard.html")