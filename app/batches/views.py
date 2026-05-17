from django.shortcuts import get_object_or_404, render, redirect
from django.utils import timezone
from django.utils.crypto import get_random_string
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.conf import settings
from django.db.models import Prefetch
from django.urls import reverse
from django.shortcuts import render, redirect, get_object_or_404
from django.db import transaction, IntegrityError

import random
from attendance.models import ClassSession,Attendance
from .models import Batch, BatchRegistrationLink, BatchStudent
from .forms import BatchEditForm
from teachers.models import TeacherProfile
from students.models import StudentProfile
from students.forms import StudentProfileEditForm
from .forms import (
    BatchCreateForm,
    BatchCreateForm,
    BatchEditForm
)


User = get_user_model()


def can_manage_batch(user, batch):
    if not user.is_authenticated:
        return False

    if user.role == "admin":
        return True

    if user.role == "teacher" and batch.assigned_teacher and batch.assigned_teacher.user == user:
        return True

    return False


def is_assigned_teacher_of_batch(user, batch):
    return (
        user.is_authenticated
        and user.role == "teacher"
        and batch.assigned_teacher
        and batch.assigned_teacher.user == user
    )


def is_batch_assigned_teacher_email(batch, email):
    if not email:
        return False

    return (
        batch.assigned_teacher
        and batch.assigned_teacher.user
        and batch.assigned_teacher.user.email.lower() == email.lower()
    )


def clear_student_registration_session(request):
    request.session.pop("student_reg_email", None)
    request.session.pop("student_reg_otp", None)
    request.session.pop("student_reg_verified", None)
    request.session.pop("student_reg_token", None)


def clear_manual_registration_session(request):
    request.session.pop("manual_reg_email", None)
    request.session.pop("manual_reg_batch_id", None)
    request.session.pop("manual_existing_user_id", None)


def redirect_dashboard(user):
    if user.role == "admin":
        return redirect("admin_dashboard")

    if user.role == "teacher":
        return redirect("teacher_dashboard")

    return redirect("student_dashboard")


@login_required
def activate_batch_registration(request, batch_id):
    batch = get_object_or_404(Batch, id=batch_id)

    if not can_manage_batch(request.user, batch):
        return HttpResponseForbidden("You are not allowed to activate this batch link.")

    if not batch.is_approved:
        messages.error(request, "This batch is not approved yet.")
        return redirect_dashboard(request.user)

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

    messages.success(request, "Batch registration link activated.")
    return redirect_dashboard(request.user)


@login_required
def deactivate_batch_registration(request, batch_id):
    batch = get_object_or_404(Batch, id=batch_id)

    if not can_manage_batch(request.user, batch):
        return HttpResponseForbidden("You are not allowed to deactivate this batch link.")

    BatchRegistrationLink.objects.filter(
        batch=batch,
        is_active=True
    ).update(
        is_active=False,
        deactivated_at=timezone.now()
    )

    messages.success(request, "Batch registration link deactivated.")
    return redirect_dashboard(request.user)


def student_email_otp_entry(request, token):
    reg_link = get_object_or_404(
        BatchRegistrationLink.objects.select_related(
            "batch",
            "batch__assigned_teacher",
            "batch__assigned_teacher__user"
        ),
        token=token
    )

    if not reg_link.batch.is_approved or not reg_link.is_active:
        return render(request, "batches/link_closed.html", {
            "batch": reg_link.batch
        })

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "send_otp":
            email = request.POST.get("email", "").strip().lower()

            if not email:
                return render(request, "batches/student_email_otp.html", {
                    "batch": reg_link.batch,
                    "show_otp": False,
                    "email": "",
                    "manual_mode": False,
                    "error": "Email is required."
                })

            if is_batch_assigned_teacher_email(reg_link.batch, email):
                return render(request, "batches/student_email_otp.html", {
                    "batch": reg_link.batch,
                    "show_otp": False,
                    "email": email,
                    "manual_mode": False,
                    "error": "Assigned teacher cannot register as a student in this batch."
                })

            otp = str(random.randint(100000, 999999))

            request.session["student_reg_email"] = email
            request.session["student_reg_otp"] = otp
            request.session["student_reg_token"] = str(token)
            request.session["student_reg_verified"] = False

            send_mail(
                subject="Your OTP for Student Registration",
                message=f"Your OTP is: {otp}",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )

            return render(request, "batches/student_email_otp.html", {
                "batch": reg_link.batch,
                "show_otp": True,
                "email": email,
                "manual_mode": False,
                "message": "OTP has been sent to your email."
            })

        if action == "verify_otp":
            email = request.POST.get("email", "").strip().lower()
            entered_otp = request.POST.get("otp", "").strip()

            saved_email = request.session.get("student_reg_email")
            saved_otp = request.session.get("student_reg_otp")
            saved_token = request.session.get("student_reg_token")

            if not saved_email or not saved_otp or saved_token != str(token):
                return render(request, "batches/student_email_otp.html", {
                    "batch": reg_link.batch,
                    "show_otp": False,
                    "email": "",
                    "manual_mode": False,
                    "error": "Please send OTP first."
                })

            if is_batch_assigned_teacher_email(reg_link.batch, saved_email):
                clear_student_registration_session(request)

                return render(request, "batches/student_email_otp.html", {
                    "batch": reg_link.batch,
                    "show_otp": False,
                    "email": "",
                    "manual_mode": False,
                    "error": "Assigned teacher cannot register as a student in this batch."
                })

            if email != saved_email:
                return render(request, "batches/student_email_otp.html", {
                    "batch": reg_link.batch,
                    "show_otp": True,
                    "email": saved_email,
                    "manual_mode": False,
                    "error": "Email does not match OTP request."
                })

            if entered_otp != saved_otp:
                return render(request, "batches/student_email_otp.html", {
                    "batch": reg_link.batch,
                    "show_otp": True,
                    "email": saved_email,
                    "manual_mode": False,
                    "error": "Invalid OTP."
                })

            request.session["student_reg_verified"] = True
            request.session["student_reg_token"] = str(token)

            existing_student = StudentProfile.objects.filter(
                user__email=saved_email
            ).first()

            if existing_student:
                if reg_link.batch.assigned_teacher and existing_student.user == reg_link.batch.assigned_teacher.user:
                    clear_student_registration_session(request)

                    return render(request, "batches/student_email_otp.html", {
                        "batch": reg_link.batch,
                        "show_otp": False,
                        "email": "",
                        "manual_mode": False,
                        "error": "Assigned teacher cannot be linked as a student in this batch."
                    })

                BatchStudent.objects.get_or_create(
                    batch=reg_link.batch,
                    student=existing_student,
                    defaults={
                        "registration_link": reg_link,
                        "is_approved": False,
                    }
                )

                clear_student_registration_session(request)

                return render(request, "batches/registration_success.html", {
                    "batch": reg_link.batch,
                    "message": "Registration submitted. Approval is pending."
                })

            return redirect("student_registration_form", token=token)

    email_value = request.session.get("student_reg_email", "")
    show_otp = bool(email_value)

    return render(request, "batches/student_email_otp.html", {
        "batch": reg_link.batch,
        "show_otp": show_otp,
        "email": email_value,
        "manual_mode": False
    })


def student_registration_form(request, token):

    reg_link = get_object_or_404(
        BatchRegistrationLink.objects.select_related(
            "batch",
            "batch__assigned_teacher",
            "batch__assigned_teacher__user"
        ),
        token=token,
        is_active=True
    )

    batch = reg_link.batch

    if not batch.is_approved:
        return render(
            request,
            "batches/link_closed.html",
            {
                "batch": batch
            }
        )

    email = request.session.get("student_reg_email")
    verified = request.session.get("student_reg_verified")
    saved_token = request.session.get("student_reg_token")

    if not email or not verified or saved_token != str(token):

        messages.error(
            request,
            "Email OTP verification is required before registration."
        )

        return redirect(
            "student_email_otp_entry",
            token=token
        )

    if is_batch_assigned_teacher_email(batch, email):

        clear_student_registration_session(request)

        messages.error(
            request,
            "Assigned teacher email cannot be registered as a student in this batch."
        )

        return redirect(
            "student_email_otp_entry",
            token=token
        )

    if request.method == "POST":

        full_name = request.POST.get(
            "full_name",
            ""
        ).strip()

        phone_number = request.POST.get(
            "phone_number",
            ""
        ).strip()

        password = request.POST.get(
            "password",
            ""
        )

        confirm_password = request.POST.get(
            "confirm_password",
            ""
        )

        aadhar_no = request.POST.get(
            "aadhar_no",
            ""
        ).strip() or None

        pin_code = request.POST.get(
            "pin_code",
            ""
        ).strip() or None

        institute_name = request.POST.get(
            "institute_name",
            ""
        ).strip() or None

        highest_education = request.POST.get(
            "highest_education",
            ""
        ).strip() or None

        year_of_passing = request.POST.get(
            "year_of_passing",
            ""
        ).strip()
        if not full_name or not phone_number:

            messages.error(
                request,
                "Full name and phone number are required."
            )

            return redirect(request.path)

        if not password or not confirm_password:

            messages.error(
                request,
                "Password and confirm password are required."
            )

            return redirect(request.path)

        if password != confirm_password:

            messages.error(
                request,
                "Password and confirm password do not match."
            )

            return redirect(request.path)

        if aadhar_no:

            if not aadhar_no.isdigit() or len(aadhar_no) != 12:

                messages.error(
                    request,
                    "Aadhaar number must be 12 digits."
                )

                return redirect(request.path)

        if pin_code:

            if not pin_code.isdigit() or len(pin_code) != 6:

                messages.error(
                    request,
                    "PIN code must be 6 digits."
                )

                return redirect(request.path)

        try:

            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    "full_name": full_name,
                    "role": "student",
                    "is_active": True,
                }
            )

            user.full_name = full_name

            if user.role not in ["admin", "teacher"]:
                user.role = "student"

            user.set_password(password)

            user.save()


            student_profile, profile_created = StudentProfile.objects.get_or_create(
                user=user
            )


            student_profile.full_name = full_name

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

            student_profile.phone_number = phone_number

            student_profile.aadhar_no = aadhar_no

            student_profile.apaar_id = request.POST.get(
                "apaar_id",
                ""
            ).strip() or None

            student_profile.institute_name = institute_name

            student_profile.highest_education = highest_education

            student_profile.year_of_passing = (
                int(year_of_passing)
                if year_of_passing
                else None
            )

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

            student_profile.pin_code = pin_code

            student_profile.address = request.POST.get(
                "address",
                ""
            ).strip() or None

            # =========================
            # SAVE PROFILE
            # =========================

            student_profile.save()

            # =========================
            # BATCH REGISTRATION
            # =========================

            batch_student, created_batch_student = BatchStudent.objects.get_or_create(
                batch=batch,
                student=student_profile,
                defaults={
                    "registration_link": reg_link,
                    "is_approved": False,
                }
            )

            if not created_batch_student:

                messages.error(
                    request,
                    "This student is already registered in this batch."
                )

                return redirect(request.path)

            clear_student_registration_session(request)

            return render(
                request,
                "batches/registration_success.html",
                {
                    "batch": batch,
                    "message": "Registration submitted. Approval is pending."
                }
            )

        except IntegrityError:

            messages.error(
                request,
                "Aadhaar number already exists."
            )

            return redirect(request.path)

    return render(
        request,
        "batches/student_registration_form.html",
        {
            "batch": batch,
            "email": email,
            "public_mode": True,
            "manual_mode": False,
        }
    )

@login_required
def manual_register_student(request, batch_id):
    batch = get_object_or_404(
        Batch.objects.select_related(
            "assigned_teacher",
            "assigned_teacher__user"
        ),
        id=batch_id
    )

    if not can_manage_batch(request.user, batch):
        return HttpResponseForbidden("You are not allowed to register students in this batch.")

    if not batch.is_approved:
        messages.error(request, "This batch is not approved yet.")
        return redirect_dashboard(request.user)

    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()

        if not email:
            return render(request, "batches/student_email_otp.html", {
                "batch": batch,
                "manual_mode": True,
                "show_otp": False,
                "email": "",
                "error": "Email is required."
            })

        if is_batch_assigned_teacher_email(batch, email):
            return render(request, "batches/student_email_otp.html", {
                "batch": batch,
                "manual_mode": True,
                "show_otp": False,
                "email": email,
                "error": "Assigned teacher cannot be registered or linked as a student in this batch."
            })

        existing_student = StudentProfile.objects.filter(
            user__email=email
        ).select_related("user").first()

        if existing_student:
            if batch.assigned_teacher and existing_student.user == batch.assigned_teacher.user:
                return render(request, "batches/student_email_otp.html", {
                    "batch": batch,
                    "manual_mode": True,
                    "show_otp": False,
                    "email": email,
                    "error": "Assigned teacher cannot be linked as a student in this batch."
                })

            BatchStudent.objects.get_or_create(
                batch=batch,
                student=existing_student,
                defaults={
                    "registration_link": None,
                    "is_approved": True,
                }
            )

            messages.success(request, f"{existing_student.user.full_name} linked to {batch.name}.")
            return redirect_dashboard(request.user)

        existing_user = User.objects.filter(email=email).first()

        request.session["manual_reg_email"] = email
        request.session["manual_reg_batch_id"] = batch.id

        if existing_user:
            request.session["manual_existing_user_id"] = existing_user.id
        else:
            request.session.pop("manual_existing_user_id", None)

        return redirect("manual_register_student_form", batch_id=batch.id)

    return render(request, "batches/student_email_otp.html", {
        "batch": batch,
        "manual_mode": True,
        "show_otp": False,
        "email": ""
    })


@login_required
def manual_register_student_form(request, batch_id):
    batch = get_object_or_404(
        Batch.objects.select_related(
            "assigned_teacher",
            "assigned_teacher__user"
        ),
        id=batch_id
    )

    if not can_manage_batch(request.user, batch):
        return HttpResponseForbidden(
            "You are not allowed to add students."
        )

    if not batch.is_approved:
        messages.error(request, "This batch is not approved yet.")
        return redirect_dashboard(request.user)

    session_batch_id = request.session.get("manual_reg_batch_id")
    email = request.session.get("manual_reg_email")
    existing_user_id = request.session.get(
        "manual_existing_user_id"
    )

    if email and is_batch_assigned_teacher_email(batch, email):
        clear_manual_registration_session(request)

        messages.error(
            request,
            "Assigned teacher cannot be registered or linked as a student in this batch."
        )

        return redirect(
            "manual_register_student",
            batch_id=batch.id
        )

    if session_batch_id != batch.id or not email:
        messages.error(
            request,
            "Manual registration session expired. Please enter email again."
        )

        return redirect(
            "manual_register_student",
            batch_id=batch.id
        )

    if request.method == "POST":

        # =========================
        # BASIC DETAILS
        # =========================

        full_name = request.POST.get(
            "full_name",
            ""
        ).strip()

        father_name = request.POST.get(
            "father_name",
            ""
        ).strip()

        mother_name = request.POST.get(
            "mother_name",
            ""
        ).strip()

        dob = request.POST.get(
            "dob",
            ""
        ).strip()

        gender = request.POST.get(
            "gender",
            ""
        ).strip()

        marital_status = request.POST.get(
            "marital_status",
            ""
        ).strip()

        category = request.POST.get(
            "category",
            ""
        ).strip()

        religion = request.POST.get(
            "religion",
            ""
        ).strip()

        # =========================
        # CONTACT DETAILS
        # =========================

        phone_number = request.POST.get(
            "phone_number",
            ""
        ).strip()

        aadhar_no = request.POST.get(
            "aadhar_no",
            ""
        ).strip()

        apaar_id = request.POST.get(
            "apaar_id",
            ""
        ).strip()

        # =========================
        # EDUCATION DETAILS
        # =========================

        highest_education = request.POST.get(
            "highest_education",
            ""
        ).strip()

        year_of_passing = request.POST.get(
            "year_of_passing",
            ""
        ).strip()

        institute_name = request.POST.get(
            "institute_name",
            ""
        ).strip()

        # =========================
        # ADDRESS DETAILS
        # =========================

        village = request.POST.get(
            "village",
            ""
        ).strip()

        post_office = request.POST.get(
            "post_office",
            ""
        ).strip()

        city = request.POST.get(
            "city",
            ""
        ).strip()

        district = request.POST.get(
            "district",
            ""
        ).strip()

        state = request.POST.get(
            "state",
            ""
        ).strip()

        pin_code = request.POST.get(
            "pin_code",
            ""
        ).strip()

        address = request.POST.get(
            "address",
            ""
        ).strip()

        # =========================
        # VALIDATION
        # =========================

        if not full_name or not phone_number or not aadhar_no:
            messages.error(
                request,
                "Full name, phone number and Aadhaar number are required."
            )

            return redirect(
                "manual_register_student_form",
                batch_id=batch.id
            )

        password_sent = False

        # =========================
        # EXISTING USER
        # =========================

        if existing_user_id:

            user = get_object_or_404(
                User,
                id=existing_user_id
            )

            if (
                batch.assigned_teacher and
                user == batch.assigned_teacher.user
            ):

                clear_manual_registration_session(request)

                messages.error(
                    request,
                    "Assigned teacher cannot be registered as a student in this batch."
                )

                return redirect(
                    "manual_register_student",
                    batch_id=batch.id
                )

            user.full_name = full_name
            user.save()

        # =========================
        # NEW USER
        # =========================

        else:

            random_password = get_random_string(length=10)

            user = User.objects.create_user(
                email=email,
                password=random_password,
                full_name=full_name,
                role="student",
                is_active=True
            )

            send_mail(
                subject="Student Account Created",
                message=(
                    f"Dear {full_name},\n\n"
                    f"Your student account has been created.\n\n"
                    f"Email: {email}\n"
                    f"Temporary Password: {random_password}\n\n"
                    f"Please login and change your password after first login."
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )

            password_sent = True

        # =========================
        # STUDENT PROFILE
        # =========================

        student_profile, profile_created = (
            StudentProfile.objects.get_or_create(
                user=user,
                defaults={

                    "full_name": full_name,
                    "father_name": father_name,
                    "mother_name": mother_name,

                    "dob": dob if dob else None,
                    "gender": gender,
                    "marital_status": marital_status,
                    "category": category,
                    "religion": religion,

                    "phone_number": phone_number,
                    "aadhar_no": aadhar_no,
                    "apaar_id": apaar_id,

                    "highest_education": highest_education,

                    "year_of_passing": (
                        int(year_of_passing)
                        if year_of_passing else None
                    ),

                    "institute_name": institute_name,

                    "village": village,
                    "post_office": post_office,
                    "city": city,
                    "district": district,
                    "state": state,
                    "pin_code": pin_code,

                    "address": address,
                }
            )
        )

        # =========================
        # UPDATE EXISTING PROFILE
        # =========================

        if not profile_created:

            student_profile.full_name = full_name
            student_profile.father_name = father_name
            student_profile.mother_name = mother_name

            student_profile.dob = (
                dob if dob else None
            )

            student_profile.gender = gender
            student_profile.marital_status = marital_status
            student_profile.category = category
            student_profile.religion = religion

            student_profile.phone_number = phone_number
            student_profile.aadhar_no = aadhar_no
            student_profile.apaar_id = apaar_id

            student_profile.highest_education = (
                highest_education
            )

            student_profile.year_of_passing = (
                int(year_of_passing)
                if year_of_passing else None
            )

            student_profile.institute_name = (
                institute_name
            )

            student_profile.village = village
            student_profile.post_office = post_office
            student_profile.city = city
            student_profile.district = district
            student_profile.state = state
            student_profile.pin_code = pin_code

            student_profile.address = address

            student_profile.save()

        # =========================
        # TEACHER CHECK
        # =========================

        if (
            batch.assigned_teacher and
            student_profile.user ==
            batch.assigned_teacher.user
        ):

            clear_manual_registration_session(request)

            messages.error(
                request,
                "Assigned teacher cannot be linked as a student in this batch."
            )

            return redirect(
                "manual_register_student",
                batch_id=batch.id
            )

        # =========================
        # LINK STUDENT TO BATCH
        # =========================

        BatchStudent.objects.get_or_create(
            batch=batch,
            student=student_profile,
            defaults={
                "registration_link": None,
                "is_approved": True,
            }
        )

        clear_manual_registration_session(request)

        # =========================
        # SUCCESS MESSAGE
        # =========================

        if password_sent:

            messages.success(
                request,
                "Student profile created, linked with batch, and temporary password sent by email."
            )

        else:

            messages.success(
                request,
                "Student profile updated and linked with batch."
            )

        return redirect_dashboard(request.user)

    return render(
        request,
        "batches/student_registration_form.html",
        {
            "batch": batch,
            "email": email,
            "manual_mode": True,
            "public_mode": False,
        }
    )

@login_required
def manual_add_student_to_batch(request, batch_id):
    batch = get_object_or_404(
        Batch.objects.select_related(
            "assigned_teacher",
            "assigned_teacher__user"
        ),
        id=batch_id
    )

    if not can_manage_batch(request.user, batch):
        return HttpResponseForbidden("You are not allowed to add students to this batch.")

    if not batch.is_approved:
        messages.error(request, "This batch is not approved yet.")
        return redirect_dashboard(request.user)

    if request.method == "POST":
        student_id = request.POST.get("student_id")
        student = get_object_or_404(
            StudentProfile.objects.select_related("user"),
            id=student_id
        )

        if batch.assigned_teacher and student.user == batch.assigned_teacher.user:
            messages.error(request, "Assigned teacher cannot be linked as a student in this batch.")
            return redirect_dashboard(request.user)

        _, created = BatchStudent.objects.get_or_create(
            batch=batch,
            student=student,
            defaults={
                "registration_link": None,
                "is_approved": True,
            }
        )

        if created:
            messages.success(request, f"{student.user.full_name} added to {batch.name}.")
        else:
            messages.info(request, f"{student.user.full_name} is already in {batch.name}.")

    return redirect_dashboard(request.user)


@login_required
def approve_batch(request, batch_id):
    if request.user.role != "admin":
        return HttpResponseForbidden("Only admin can approve batches.")

    batch = get_object_or_404(Batch, id=batch_id)
    batch.is_approved = True
    batch.save()

    messages.success(request, "Batch approved successfully.")
    return redirect("admin_dashboard")


@login_required
def reject_batch(request, batch_id):
    if request.user.role != "admin":
        return HttpResponseForbidden("Only admin can reject batches.")

    batch = get_object_or_404(Batch, id=batch_id)
    batch.delete()

    messages.success(request, "Batch rejected and deleted.")
    return redirect("admin_dashboard")


@login_required
def approve_batch_student(request, batch_student_id):
    batch_student = get_object_or_404(
        BatchStudent.objects.select_related("batch", "batch__assigned_teacher__user"),
        id=batch_student_id
    )

    if not can_manage_batch(request.user, batch_student.batch):
        return HttpResponseForbidden("You are not allowed to approve this student.")

    if batch_student.batch.assigned_teacher and batch_student.student.user == batch_student.batch.assigned_teacher.user:
        batch_student.delete()
        messages.error(request, "Assigned teacher cannot be approved as a student in this batch.")
        return redirect("batch_student_list", batch_id=batch_student.batch.id)

    batch_student.is_approved = True
    batch_student.save()

    messages.success(request, "Student approved successfully.")
    return redirect("batch_student_list", batch_id=batch_student.batch.id)


@login_required
def reject_batch_student(request, batch_student_id):
    batch_student = get_object_or_404(
        BatchStudent.objects.select_related("batch", "batch__assigned_teacher__user"),
        id=batch_student_id
    )

    if not can_manage_batch(request.user, batch_student.batch):
        return HttpResponseForbidden("You are not allowed to reject this student.")

    batch_id = batch_student.batch.id
    batch_student.delete()

    messages.success(request, "Student rejected. Student profile is still saved.")
    return redirect("batch_student_list", batch_id=batch_id)

@login_required
def edit_batch_student(request, batch_id, student_id):
    batch = get_object_or_404(
        Batch.objects.select_related(
            "assigned_teacher",
            "assigned_teacher__user",
            "course",
            "course__course_type"
        ),
        id=batch_id,
        is_approved=True
    )

    if not can_manage_batch(request.user, batch):
        return HttpResponseForbidden("You are not allowed to edit this student.")

    student_profile = get_object_or_404(
        StudentProfile.objects.select_related("user"),
        id=student_id
    )

    if batch.assigned_teacher and student_profile.user == batch.assigned_teacher.user:
        messages.error(request, "Assigned teacher cannot be edited as a student in this batch.")
        return redirect("batch_student_list", batch_id=batch.id)

    batch_student = get_object_or_404(
        BatchStudent,
        batch=batch,
        student=student_profile
    )

    edit_user = student_profile.user
    next_url = reverse("batch_student_list", args=[batch.id])

    if request.method == "POST":
        full_name = request.POST.get("full_name", "").strip()
        phone_number = request.POST.get("phone_number", "").strip()

        aadhar_no = request.POST.get("aadhar_no", "").strip() or None
        pin_code = request.POST.get("pin_code", "").strip() or None
        year_of_passing = request.POST.get("year_of_passing") or None

        if not full_name or not phone_number:
            messages.error(request, "Full name, phone number, and roll number are required.")
            return redirect(
                "edit_batch_student",
                batch_id=batch.id,
                student_id=student_profile.id
            )

        if aadhar_no and (not aadhar_no.isdigit() or len(aadhar_no) != 12):
            messages.error(request, "Aadhaar number must be 12 digits.")
            return redirect(
                "edit_batch_student",
                batch_id=batch.id,
                student_id=student_profile.id
            )

        if pin_code and (not pin_code.isdigit() or len(pin_code) != 6):
            messages.error(request, "PIN code must be 6 digits.")
            return redirect(
                "edit_batch_student",
                batch_id=batch.id,
                student_id=student_profile.id
            )

        edit_user.full_name = full_name

        if edit_user.role not in ["admin", "teacher"]:
            edit_user.role = "student"

        edit_user.save()

        student_profile.full_name = full_name

        student_profile.father_name = request.POST.get("father_name", "").strip() or None
        student_profile.mother_name = request.POST.get("mother_name", "").strip() or None
        student_profile.dob = request.POST.get("dob") or None
        student_profile.gender = request.POST.get("gender") or None
        student_profile.marital_status = request.POST.get("marital_status") or None
        student_profile.category = request.POST.get("category") or None
        student_profile.religion = request.POST.get("religion") or None

        student_profile.phone_number = phone_number
        student_profile.aadhar_no = aadhar_no
        student_profile.apaar_id = request.POST.get("apaar_id", "").strip() or None
        student_profile.year_of_passing = year_of_passing

        student_profile.village = request.POST.get("village", "").strip() or None
        student_profile.post_office = request.POST.get("post_office", "").strip() or None
        student_profile.city = request.POST.get("city", "").strip() or None
        student_profile.district = request.POST.get("district", "").strip() or None
        student_profile.state = request.POST.get("state", "").strip() or None
        student_profile.pin_code = pin_code
        student_profile.address = request.POST.get("address", "").strip() or None

        student_profile.save()

        messages.success(request, "Student profile updated successfully.")
        return redirect(next_url)

    return render(request, "core/edit_student_profile.html", {
        "student_profile": student_profile,
        "edit_user": edit_user,
        "is_admin_edit": True,
        "batch": batch,
        "batch_id": batch.id,
        "source_batch_id": batch.id,
        "batch_student": batch_student,
        "next_url": next_url,
    })
@login_required
def batch_attendance_report(request, batch_id):

    if request.user.role not in ["admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    batch = get_object_or_404(
        Batch.objects.select_related(
            "course",
            "course__course_type",
            "assigned_teacher",
            "assigned_teacher__user",
        ),
        id=batch_id,
        is_approved=True
    )

    if request.user.role == "teacher":
        teacher = get_object_or_404(TeacherProfile, user=request.user)

        if batch.assigned_teacher != teacher:
            return render(request, "core/unauthorized.html", status=403)

    sessions = ClassSession.objects.filter(batch=batch)

    total_sessions = sessions.count()   # ✅ ADD THIS

    approved_students = BatchStudent.objects.filter(
        batch=batch,
        is_approved=True
    ).select_related("student", "student__user")

    attendance_rows = []

    for batch_student in approved_students:
        student = batch_student.student

        attendance_qs = Attendance.objects.filter(
            session__batch=batch,
            student=student
        )

        total_classes = attendance_qs.count()
        present_count = attendance_qs.filter(status="present").count()
        absent_count = attendance_qs.filter(status="absent").count()

        percentage = round((present_count / total_classes) * 100, 2) if total_classes else 0

        attendance_rows.append({
            "student": student,
            "present": present_count,
            "absent": absent_count,
            "percentage": percentage,
        })

    return render(
        request,
        "batches/batch_attendance_report.html",
        {
            "batch": batch,
            "attendance_rows": attendance_rows,
            "total_sessions": total_sessions,  
        }
    )    
    

@login_required
def edit_batch(request, batch_id):
    batch = get_object_or_404(
        Batch.objects.select_related(
            "course",
            "course__course_type",
            "assigned_teacher",
            "assigned_teacher__user"
        ),
        id=batch_id,
        is_approved=True
    )

    if not can_manage_batch(request.user, batch):
        return HttpResponseForbidden("You are not allowed to edit this batch.")

    if request.method == "POST":
        form = BatchEditForm(request.POST, instance=batch)

        if request.user.role == "teacher":
            form.fields.pop("assigned_teacher", None)

        if form.is_valid():
            edited_batch = form.save(commit=False)

            if request.user.role == "teacher":
                edited_batch.assigned_teacher = batch.assigned_teacher
                edited_batch.is_approved = True

            edited_batch.save()

            messages.success(request, "Batch updated successfully.")
            return redirect("admin_approved_batches")

        messages.error(request, "Please correct the errors below.")

    else:
        form = BatchEditForm(instance=batch)

        if request.user.role == "teacher":
            form.fields.pop("assigned_teacher", None)

    return render(request, "batches/edit_batch.html", {
        "batch": batch,
        "form": form,
    })


@login_required
def end_batch(request, batch_id):
    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    batch = get_object_or_404(Batch, id=batch_id)

    if request.method == "POST":
        batch.is_closed = True
        batch.ended_at = timezone.now()
        batch.save(update_fields=["is_closed", "ended_at", "updated_at"])

        if hasattr(batch, "active_link") and batch.active_link:
            batch.active_link.is_active = False
            batch.active_link.deactivated_at = timezone.now()
            batch.active_link.save()

        messages.success(request, "Batch ended successfully.")
        return redirect("admin_approved_batches")

    return redirect("admin_approved_batches")


@login_required
def batch_student_list(request, batch_id):
    batch = get_object_or_404(
        Batch.objects.select_related(
            "assigned_teacher__user",
            "course",
            "course__course_type"
        ).prefetch_related(
            Prefetch(
                "batch_students",
                queryset=BatchStudent.objects.select_related(
                    "student__user",
                    "registration_link"
                ).order_by("-created_at")
            )
        ),
        id=batch_id
    )

    if not can_manage_batch(request.user, batch):
        return HttpResponseForbidden("You are not allowed to view students of this batch.")

    if request.user.role == "admin":
        back_url = reverse("admin_dashboard")
        back_text = "Back to Admin Dashboard"
    elif request.user.role == "teacher":
        back_url = reverse("teacher_dashboard")
        back_text = "Back to Teacher Dashboard"
    else:
        back_url = reverse("student_dashboard")
        back_text = "Back to Student Dashboard"

    return render(request, "batches/batch_student_list.html", {
        "batch": batch,
        "batch_students": batch.batch_students.all(),
        "back_url": back_url,
        "back_text": back_text,
    })

@login_required
def student_admission_form(request, batch_id, student_id):
    batch = get_object_or_404(
        Batch.objects.select_related(
            "course",
            "course__course_type",
            "assigned_teacher",
            "assigned_teacher__user"
        ),
        id=batch_id
    )

    if not can_manage_batch(request.user, batch):
        return HttpResponseForbidden("You are not allowed to view this form.")

    student_profile = get_object_or_404(
        StudentProfile.objects.select_related("user"),
        id=student_id
    )

    batch_student = get_object_or_404(
        BatchStudent.objects.select_related("registration_link"),
        batch=batch,
        student=student_profile
    )

    return render(request, "core/print_admission_form_pdf.html", {
        "batch": batch,
        "student_profile": student_profile,
        "edit_user": student_profile.user,
        "batch_student": batch_student,
    })
@login_required
def print_batch_student_forms(request, batch_id):
    batch = get_object_or_404(
        Batch.objects.select_related(
            "course",
            "course__course_type",
            "assigned_teacher",
            "assigned_teacher__user"
        ),
        id=batch_id
    )

    if not can_manage_batch(request.user, batch):
        return HttpResponseForbidden("You are not allowed to print these forms.")

    batch_students = BatchStudent.objects.filter(
        batch=batch
    ).select_related(
        "student",
        "student__user",
        "registration_link"
    ).order_by("student__user__full_name")

    return render(request, "core/print_batch_student_forms.html", {
        "batch": batch,
        "batch_students": batch_students,
    })
def export_attendance_report(request, batch_id):
    wb = Workbook()
    ws = wb.active
    ws.title = "Attendance Report"

    ws.append(["Student", "Present", "Absent", "Percentage"])

    records = Attendance.objects.filter(batch_id=batch_id)

    for r in records:
        ws.append([
            r.student.user.full_name,
            r.present,
            r.absent,
            r.percentage
        ])

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = f'attachment; filename="attendance_batch_{batch_id}.xlsx"'

    wb.save(response)
    return response