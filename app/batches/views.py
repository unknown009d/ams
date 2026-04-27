from django.shortcuts import get_object_or_404, render, redirect
from django.utils import timezone
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from .models import Batch, BatchRegistrationLink, BatchStudent


def can_manage_batch_link(user, batch):
    if user.role == "admin":
        return True

    if user.role == "teacher" and batch.assigned_teacher and batch.assigned_teacher.user == user:
        return True

    return False


@login_required
def activate_batch_registration(request, batch_id):
    batch = get_object_or_404(Batch, id=batch_id)

    if not can_manage_batch_link(request.user, batch):
        return HttpResponseForbidden("You are not allowed to activate this batch link.")

    BatchRegistrationLink.objects.filter(
        batch=batch,
        is_active=True
    ).update(
        is_active=False,
        deactivated_at=timezone.now()
    )

    BatchRegistrationLink.objects.create(
        batch=batch,
        created_by=request.user,
        is_active=True
    )

    if request.user.role == "admin":
        return redirect("admin_dashboard")
    return redirect("teacher_dashboard")


@login_required
def deactivate_batch_registration(request, batch_id):
    batch = get_object_or_404(Batch, id=batch_id)

    if not can_manage_batch_link(request.user, batch):
        return HttpResponseForbidden("You are not allowed to deactivate this batch link.")

    BatchRegistrationLink.objects.filter(
        batch=batch,
        is_active=True
    ).update(
        is_active=False,
        deactivated_at=timezone.now()
    )

    if request.user.role == "admin":
        return redirect("admin_dashboard")
    return redirect("teacher_dashboard")


def register_with_batch_link(request, token):
    reg_link = get_object_or_404(BatchRegistrationLink, token=token)

    if not reg_link.is_active:
        return render(request, "batches/link_closed.html", {"batch": reg_link.batch})

    if request.method == "POST":
        return render(request, "batches/registration_success.html", {"batch": reg_link.batch})

    return render(request, "batches/student_registration_form.html", {"batch": reg_link.batch})