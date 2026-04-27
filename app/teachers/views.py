from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect

from .forms import TeacherCreateForm


@login_required
def teacher_create(request):
    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    if request.method == "POST":
        form = TeacherCreateForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Teacher created successfully.")
            return redirect("admin_dashboard")
    else:
        form = TeacherCreateForm()

    return render(request, "teachers/teacher_create.html", {"form": form})