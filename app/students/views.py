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

        student_profile = get_object_or_404(
            StudentProfile,
            id=student_id
        )

        edit_user = student_profile.user

    else:

        student_profile = get_object_or_404(
            StudentProfile,
            user=request.user
        )

        edit_user = request.user

    if request.method == "POST":

        # =========================
        # USER DETAILS
        # =========================

        edit_user.full_name = request.POST.get(
            "full_name",
            ""
        ).strip()

        edit_user.save()


        # =========================
        # PERSONAL DETAILS
        # =========================

        student_profile.full_name = request.POST.get(
            "full_name",
            ""
        ).strip() or None

        student_profile.father_name = request.POST.get(
            "father_name",
            ""
        ).strip() or None

        student_profile.mother_name = request.POST.get(
            "mother_name",
            ""
        ).strip() or None

        student_profile.dob = request.POST.get(
            "dob"
        ) or None

        student_profile.gender = request.POST.get(
            "gender"
        ) or None

        student_profile.marital_status = request.POST.get(
            "marital_status"
        ) or None

        student_profile.category = request.POST.get(
            "category"
        ) or None

        student_profile.religion = request.POST.get(
            "religion"
        ) or None


        # =========================
        # CONTACT & ACADEMIC
        # =========================

        student_profile.phone_number = request.POST.get(
            "phone_number",
            ""
        ).strip() or None

        student_profile.aadhar_no = request.POST.get(
            "aadhar_no",
            ""
        ).strip() or None

        student_profile.apaar_id = request.POST.get(
            "apaar_id",
            ""
        ).strip() or None

        student_profile.highest_education = request.POST.get(
            "highest_education",
            ""
        ).strip() or None

        student_profile.institute_name = request.POST.get(
            "institute_name",
            ""
        ).strip() or None

        student_profile.department_name = request.POST.get(
            "department_name",
            ""
        ).strip() or None

        year_of_passing = request.POST.get(
            "year_of_passing",
            ""
        ).strip()

        student_profile.year_of_passing = (
            int(year_of_passing)
            if year_of_passing
            else None
        )


        # =========================
        # ADDRESS DETAILS
        # =========================

        student_profile.village = request.POST.get(
            "village",
            ""
        ).strip() or None

        student_profile.post_office = request.POST.get(
            "post_office",
            ""
        ).strip() or None

        student_profile.city = request.POST.get(
            "city",
            ""
        ).strip() or None

        student_profile.district = request.POST.get(
            "district",
            ""
        ).strip() or None

        student_profile.state = request.POST.get(
            "state",
            ""
        ).strip() or None

        student_profile.pin_code = request.POST.get(
            "pin_code",
            ""
        ).strip() or None

        student_profile.address = request.POST.get(
            "address",
            ""
        ).strip() or None


        # =========================
        # SAVE PROFILE
        # =========================

        student_profile.save()


        # =========================
        # PASSWORD CHANGE
        # =========================

        if not is_admin_edit:

            current_password = request.POST.get(
                "current_password"
            )

            new_password = request.POST.get(
                "new_password"
            )

            confirm_password = request.POST.get(
                "confirm_password"
            )

            if new_password or confirm_password:

                if not edit_user.check_password(current_password):
                    messages.error(
                        request,
                        "Current password is incorrect."
                    )
                    return redirect(request.path)

                if new_password != confirm_password:
                    messages.error(
                        request,
                        "New password and confirm password do not match."
                    )
                    return redirect(request.path)

                edit_user.set_password(new_password)
                edit_user.save()


        messages.success(
            request,
            "Student profile updated successfully."
        )

        if batch_id:
            return redirect(
                "batch_student_list",
                batch_id=batch_id
            )

        if is_admin_edit:
            return redirect(
                "admin_student_approvals"
            )

        return redirect(
            "student_dashboard"
        )

    return render(request, "students/edit_student_profile.html", {

        "student_profile": student_profile,
        "edit_user": edit_user,
        "is_admin_edit": is_admin_edit,
        "batch_id": batch_id,

    })