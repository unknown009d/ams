from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404

from teachers.models import TeacherProfile
from students.models import StudentProfile
from batches.models import Batch, BatchStudent
from batches.forms import BatchCreateForm

from courses.models import Course
from courses.forms import CourseCreateForm

def index(request):
    return render(request, "core/index.html")

@login_required
def admin_dashboard(request):
    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    batch_form = BatchCreateForm()
    course_form = CourseCreateForm()

    if request.method == "POST":
        form_type = request.POST.get("form_type")

        if form_type == "create_course":
            course_form = CourseCreateForm(request.POST)

            if course_form.is_valid():
                course_form.save()
                messages.success(request, "Course created successfully.")
                return redirect("admin_dashboard")
            else:
                messages.error(request, course_form.errors)

        elif form_type == "create_batch":
            batch_form = BatchCreateForm(request.POST)

            if batch_form.is_valid():
                batch_form.save()
                messages.success(request, "Batch created successfully.")
                return redirect("admin_dashboard")
            else:
                messages.error(request, batch_form.errors)

    teachers = TeacherProfile.objects.select_related("user").prefetch_related("batches").all()
    students = StudentProfile.objects.select_related("user").all()
    courses = Course.objects.select_related("course_type").all()

    batches = Batch.objects.select_related(
        "course",
        "course__course_type",
        "assigned_teacher__user"
    ).prefetch_related("registration_links").order_by("name")

    for batch in batches:
        batch.active_link = batch.registration_links.filter(is_active=True).first()

    has_student_profile = StudentProfile.objects.filter(user=request.user).exists()

    return render(request, "core/admin_dashboard.html", {
        "batch_form": batch_form,
        "course_form": course_form,
        "teachers": teachers,
        "students": students,
        "courses": courses,
        "batches": batches,
        "has_student_profile": has_student_profile,
    })

@login_required
def teacher_dashboard(request):
    if request.user.role != "teacher":
        return render(request, "core/unauthorized.html", status=403)

    teacher = get_object_or_404(TeacherProfile, user=request.user)

    batches = Batch.objects.filter(
        assigned_teacher=teacher
    ).prefetch_related(
        "registration_links"
    ).order_by("name")

    for batch in batches:
        batch.active_link = batch.registration_links.filter(is_active=True).first()

    has_student_profile = StudentProfile.objects.filter(user=request.user).exists()

    return render(request, "core/teacher_dashboard.html", {
        "teacher": teacher,
        "batches": batches,
        "has_student_profile": has_student_profile,
    })


@login_required
def student_dashboard(request):
    student_profile = StudentProfile.objects.filter(user=request.user).first()

    if not student_profile:
        return render(request, "core/unauthorized.html", status=403)

    batch_students = BatchStudent.objects.filter(
        student=student_profile
    ).select_related("batch", "registration_link")

    return render(request, "core/student_dashboard.html", {
        "student_profile": student_profile,
        "batch_students": batch_students,
    })