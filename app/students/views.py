from django.contrib import messages
from django.shortcuts import render, redirect
from accounts.models import User
from .models import StudentProfile
from .forms import StudentSignupForm
from django.contrib.auth.decorators import login_required

def student_signup(request):
    form = StudentSignupForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"]

        if User.objects.filter(email=email).exists():
            messages.error(request, "Email already exists.")
            return render(request, "students/signup.html", {"form": form})

        if StudentProfile.objects.filter(aadhar_no=form.cleaned_data["aadhar_no"]).exists():
            messages.error(request, "Aadhar number already exists.")
            return render(request, "students/signup.html", {"form": form})

        if StudentProfile.objects.filter(roll_number=form.cleaned_data["roll_number"]).exists():
            messages.error(request, "Roll number already exists.")
            return render(request, "students/signup.html", {"form": form})

        user = User.objects.create_user(
            email=form.cleaned_data["email"],
            password=form.cleaned_data["password"],
            full_name=form.cleaned_data["full_name"],
            role="student",
            is_active=True
        )

        StudentProfile.objects.create(
            user=user,
            address=form.cleaned_data["address"],
            phone_number=form.cleaned_data["phone_number"],
            aadhar_no=form.cleaned_data["aadhar_no"],
            roll_number=form.cleaned_data["roll_number"]
        )

        messages.success(request, "Student account created successfully. Please sign in.")
        return redirect("signin")

    return render(request, "students/signup.html", {"form": form})

@login_required
def edit_student_profile(request, student_id=None, batch_id=None):
    is_admin_edit = student_id is not None

    if is_admin_edit:
        if request.user.role not in ["admin", "teacher"]:
            return render(request, "core/unauthorized.html", status=403)

        student_profile = get_object_or_404(StudentProfile, id=student_id)
        edit_user = student_profile.user

    else:
        student_profile = get_object_or_404(StudentProfile, user=request.user)
        edit_user = request.user

    if request.method == "POST":
        edit_user.full_name = request.POST.get("full_name", "").strip()
        edit_user.save(update_fields=["full_name"])

        student_profile.phone_number = request.POST.get("phone_number", "").strip()
        student_profile.aadhar_no = request.POST.get("aadhar_no", "").strip()
        student_profile.roll_number = request.POST.get("roll_number", "").strip()
        student_profile.address = request.POST.get("address", "").strip()
        student_profile.save()

        messages.success(request, "Student profile updated successfully.")

        if batch_id:
            return redirect("batch_student_list", batch_id=batch_id)

        if is_admin_edit:
            return redirect("admin_student_approvals")

        return redirect("student_dashboard")

    return render(request, "students/edit_student_profile.html", {
        "student_profile": student_profile,
        "edit_user": edit_user,
        "is_admin_edit": is_admin_edit,
        "batch_id": batch_id,
    })