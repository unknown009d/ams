from django.shortcuts import get_object_or_404, render, redirect
from django.utils import timezone
from django.utils.crypto import get_random_string
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden, HttpResponse
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.conf import settings
from django.db.models import Prefetch
from django.urls import reverse
from django.shortcuts import render, redirect, get_object_or_404
from django.db import transaction, IntegrityError
import os
from django.core.files.storage import default_storage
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

from students.utils import process_uploaded_document
from django.core.exceptions import ValidationError


import csv
from batches.models import BatchStudent, Batch
from django.utils.timezone import localtime

from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from django.http import JsonResponse

from core.utils.email import send_html_email
import time
from core.push import send_push_to_user
from accounts.models import CenterCoordinatorProfile



User = get_user_model()

def can_manage_batch(user, batch):
    if not user.is_authenticated:
        return False

    if user.role == "admin":
        return True

    if (
        user.role == "teacher"
        and batch.assigned_teacher
        and batch.assigned_teacher.user == user
    ):
        return True

    if user.role == "center_coordinator":

        coordinator = CenterCoordinatorProfile.objects.filter(
            user=user
        ).prefetch_related("centres").first()

        print("BATCH CENTRE:", batch.centre)
        print("COORDINATOR CENTRES:", list(coordinator.centres.all()))

        if not coordinator:
            return False

        return coordinator.centres.filter(
            id=batch.centre_id
        ).exists()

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

    if user.role == "center_coordinator":
        return redirect("coordinator_dashboard")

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

        if action == "reset_email":
            clear_student_registration_session(request)

            return render(request, "batches/student_email_otp.html", {
                "batch": reg_link.batch,
                "show_otp": False,
                "email": "",
                "manual_mode": False,
            })
        
        if action == "send_otp":
            email = request.POST.get("email", "").strip().lower()
            last_sent = request.session.get("student_reg_otp_sent_at")

            if last_sent:
                elapsed = time.time() - last_sent

                if elapsed < 60:
                    remaining = int(60 - elapsed)

                    return render(request, "batches/student_email_otp.html", {
                        "batch": reg_link.batch,
                        "show_otp": True,
                        "email": email,
                        "manual_mode": False,
                        "error": f"Please wait {remaining}s before requesting another OTP."
                    })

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

            try:
                send_html_email(
                    subject="Your OTP for Student Registration",
                    template="emails/otp_registration.html",
                    context={"otp": otp, "valid_minutes": 10},
                    recipient=email,
                )

            except Exception:
                return render(request, "batches/student_email_otp.html", {
                    "batch": reg_link.batch,
                    "show_otp": False,
                    "email": email,
                    "manual_mode": False,
                    "error": "Failed to send OTP email. Please try again."
                })

            request.session["student_reg_email"] = email
            request.session["student_reg_otp"] = otp
            request.session["student_reg_token"] = str(token)
            request.session["student_reg_verified"] = False
            request.session["student_reg_otp_sent_at"] = time.time()

            return render(request, "batches/student_email_otp.html", {
                "batch": reg_link.batch,
                "show_otp": True,
                "email": email,
                "manual_mode": False,
                "message": "OTP has been sent to your email. Please check spam (if not recieved)"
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

                _, created = BatchStudent.objects.get_or_create(
                    batch=reg_link.batch,
                    student=existing_student,
                    defaults={
                        "registration_link": reg_link,
                        "is_approved": False,
                    }
                )

                clear_student_registration_session(request)

                # Notify teacher only if this is a new batch join request
                if created:
                    teacher_user = (
                        reg_link.batch.assigned_teacher.user
                        if reg_link.batch.assigned_teacher else None
                    )
                    if teacher_user:
                        try:
                            send_push_to_user(
                                teacher_user,
                                title="New batch join request",
                                body=f"{existing_student.full_name or existing_student.user.full_name} has requested to join {reg_link.batch.name}. Approval pending.",
                                url="/student-approvals/live/",
                            )
                        except Exception:
                            pass 

                return render(request, "batches/registration_success.html", {
                    "batch": reg_link.batch,
                    "message": "Registration submitted. Approval is pending."
                })

            return redirect("student_registration_form", token=token)

    email_value = request.session.get("student_reg_email", "")
    show_otp = bool(
        request.session.get("student_reg_email")
        and request.session.get("student_reg_otp")
    )

    return render(request, "batches/student_email_otp.html", {
        "batch": reg_link.batch,
        "show_otp": show_otp,
        "email": email_value,
        "manual_mode": False
    })


""" def student_registration_form(request, token):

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

        # =========================
        # BASIC DETAILS
        # =========================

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

        # =========================
        # VALIDATION
        # =========================

        if not full_name or not phone_number:

            messages.error(
                request,
                "Full name and phone number are required."
            )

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

        if not password or not confirm_password:

            messages.error(
                request,
                "Password and confirm password are required."
            )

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

        if password != confirm_password:

            messages.error(
                request,
                "Password and confirm password do not match."
            )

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

        if aadhar_no:

            if not aadhar_no.isdigit() or len(aadhar_no) != 12:

                messages.error(
                    request,
                    "Aadhaar number must be 12 digits."
                )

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

        if pin_code:

            if not pin_code.isdigit() or len(pin_code) != 6:

                messages.error(
                    request,
                    "PIN code must be 6 digits."
                )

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

        # =========================
        # CREATE / UPDATE USER
        # =========================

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

            # =========================
            # STUDENT PROFILE
            # =========================

            student_profile, profile_created = StudentProfile.objects.get_or_create(
                user=user
            )

            # =========================
            # PERSONAL DETAILS
            # =========================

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

            # =========================
            # CONTACT & EDUCATION
            # =========================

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

            student_profile.pin_code = pin_code

            # student_profile.address = request.POST.get(
            #     "address",
            #     ""
            # ).strip() 
            # =========================
            # PHOTO
            # =========================

            photo = request.FILES.get("photo")

            # =========================
            # SAVE PHOTO
            # =========================
            if photo:
                try:
                
                    new_photo = process_uploaded_photo(
                        photo=photo,
                        full_name=full_name,
                        aadhar_no=aadhar_no,
                        old_photo=student_profile.photo
                    )

                    student_profile.photo = new_photo

                except ValidationError as e:
                
                    messages.error(
                        request,
                        e.message
                    )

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
 """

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


""" @login_required
def manual_register_student_form(request, batch_id):
    batch = get_object_or_404(
        Batch.objects.select_related("assigned_teacher", "assigned_teacher__user"),
        id=batch_id
    )

    if not can_manage_batch(request.user, batch):
        return HttpResponseForbidden("You are not allowed to add students.")

    if not batch.is_approved:
        messages.error(request, "This batch is not approved yet.")
        return redirect_dashboard(request.user)

    session_batch_id = request.session.get("manual_reg_batch_id")
    email = request.session.get("manual_reg_email")

    if email and is_batch_assigned_teacher_email(batch, email):
        clear_manual_registration_session(request)
        messages.error(request, "Assigned teacher cannot be registered or linked as a student in this batch.")
        return redirect("manual_register_student", batch_id=batch.id)

    if session_batch_id != batch.id or not email:
        messages.error(request, "Manual registration session expired. Please enter email again.")
        return redirect("manual_register_student", batch_id=batch.id)

    # ---- If a profile already exists, link to batch and go straight to the edit page ----
    existing_profile = (
        StudentProfile.objects
        .select_related("user")
        .filter(user__email=email)
        .first()
    )

    if existing_profile:
        if batch.assigned_teacher and existing_profile.user == batch.assigned_teacher.user:
            clear_manual_registration_session(request)
            messages.error(request, "Assigned teacher cannot be linked as a student in this batch.")
            return redirect("manual_register_student", batch_id=batch.id)

        BatchStudent.objects.get_or_create(
            batch=batch,
            student=existing_profile,
            defaults={"registration_link": None, "is_approved": True},
        )
        clear_manual_registration_session(request)
        messages.info(request, "This student already exists. You can update their details here.")
        return redirect("edit_batch_student", batch_id=batch.id, student_id=existing_profile.id)

    if request.method == "POST":

        full_name    = request.POST.get("full_name", "").strip()
        phone_number = request.POST.get("phone_number", "").strip()
        aadhar_no    = request.POST.get("aadhar_no", "").strip() or None
        pin_code     = request.POST.get("pin_code", "").strip() or None
        photo        = request.FILES.get("photo")

        if not full_name or not phone_number:
            messages.error(request, "Full name and phone number are required.")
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

        if aadhar_no and (not aadhar_no.isdigit() or len(aadhar_no) != 12):
            messages.error(request, "Aadhaar number must be 12 digits.")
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

        if pin_code and (not pin_code.isdigit() or len(pin_code) != 6):
            messages.error(request, "PIN code must be 6 digits.")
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

        # Process photo BEFORE opening the transaction so a bad image doesn't abort it
        processed_photo = None
        if photo:
            try:
            
                processed_photo = process_uploaded_photo(
                    photo=photo,
                    full_name=full_name,
                    aadhar_no=aadhar_no,
                )


            except ValidationError as e:
            
                messages.error(
                    request,
                    e.message
                )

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

        random_password = get_random_string(length=10)
        created_user = False

        try:
            with transaction.atomic():
                # Look up by email every time — never trust a stale session flag
                user = User.objects.filter(email=email).first()

                if user is None:
                    user = User.objects.create_user(
                        email=email,
                        password=random_password,
                        full_name=full_name,
                        role="student",
                        is_active=True,
                    )
                    created_user = True
                else:
                    if batch.assigned_teacher and user == batch.assigned_teacher.user:
                        messages.error(request, "Assigned teacher cannot be registered as a student in this batch.")
                        return redirect("manual_register_student", batch_id=batch.id)
                    user.full_name = full_name
                    if user.role not in ["admin", "teacher"]:
                        user.role = "student"
                    user.save()

                student_profile, _ = StudentProfile.objects.get_or_create(user=user)

                student_profile.full_name      = full_name
                student_profile.father_name    = request.POST.get("father_name", "").strip() or None
                student_profile.mother_name    = request.POST.get("mother_name", "").strip() or None
                student_profile.dob            = request.POST.get("dob") or None
                student_profile.gender         = request.POST.get("gender") or None
                student_profile.marital_status = request.POST.get("marital_status") or None
                student_profile.category       = request.POST.get("category") or None
                student_profile.religion       = request.POST.get("religion") or None
                student_profile.phone_number   = phone_number
                student_profile.aadhar_no      = aadhar_no
                student_profile.apaar_id       = request.POST.get("apaar_id", "").strip() or None
                student_profile.institute_name = request.POST.get("institute_name", "").strip() or None
                student_profile.highest_education = request.POST.get("highest_education", "").strip() or None

                yop = request.POST.get("year_of_passing", "").strip()
                student_profile.year_of_passing = int(yop) if yop else None

                student_profile.village     = request.POST.get("village", "").strip() or None
                student_profile.post_office = request.POST.get("post_office", "").strip() or None
                student_profile.city        = request.POST.get("city", "").strip() or None
                student_profile.district    = request.POST.get("district", "").strip() or None
                student_profile.state       = request.POST.get("state", "").strip() or None
                student_profile.pin_code    = pin_code

                if processed_photo is not None:
                    student_profile.photo = processed_photo

                student_profile.save()

                if batch.assigned_teacher and student_profile.user == batch.assigned_teacher.user:
                    messages.error(request, "Assigned teacher cannot be linked as a student in this batch.")
                    return redirect("manual_register_student", batch_id=batch.id)

                BatchStudent.objects.get_or_create(
                    batch=batch,
                    student=student_profile,
                    defaults={"registration_link": None, "is_approved": True},
                )

        except IntegrityError as e:
            print("INTEGRITY ERROR:", str(e))
            msg = str(e).lower()
            if "aadhar" in msg or "aadhaar" in msg:
                messages.error(request, "This Aadhaar number is already registered to another student.")
            elif "email" in msg:
                messages.error(request, "A user with this email already exists.")
            else:
                messages.error(request, "Could not save student. Please check the entered details.")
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

        # Email only after the transaction has actually committed
        if created_user:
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
                fail_silently=True,
            )

        clear_manual_registration_session(request)

        if created_user:
            messages.success(request, "Student profile created, linked with batch, and temporary password sent by email.")
        else:
            messages.success(request, "Student profile updated and linked with batch.")

        return redirect_dashboard(request.user)

    return render(request, "batches/student_registration_form.html", {
        "batch": batch,
        "email": email,
        "manual_mode": True,
        "public_mode": False,
    })
 """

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
        # student_profile.address = request.POST.get("address", "").strip() or None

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

    if request.user.role not in ["admin","center_coordinator", "teacher"]:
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

    total_sessions = sessions.count()

    approved_students = BatchStudent.objects.filter(
        batch=batch,
        is_approved=True
    ).select_related("student", "student__user").order_by("status","student__id")

    attendance_rows = []

    for batch_student in approved_students:
        student = batch_student.student
        student_status = batch_student.status.lower()

        attendance_qs = Attendance.objects.filter(
            session__batch=batch,
            student=student
        )

        total_classes = total_sessions
        present_count = attendance_qs.filter(status="present").count()
        """ absent_count = attendance_qs.filter(status="absent").count() """
        absent_count = total_classes - present_count

        percentage = round((present_count / total_classes) * 100, 2) if total_classes else 0

        attendance_rows.append({
            "student": student,
            "present": present_count,
            "absent": absent_count,
            "percentage": percentage,
            "student_status": student_status,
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
                ).order_by("status","-created_at")
            )
        ),
        id=batch_id
    )

    if not can_manage_batch(request.user, batch):
        return HttpResponseForbidden(
            "You are not allowed to view students of this batch."
        )

    if request.user.role == "admin":
        back_url = reverse("admin_dashboard")
        back_text = "Back to Admin Dashboard"

    elif request.user.role == "teacher":
        back_url = reverse("teacher_dashboard")
        back_text = "Back to Teacher Dashboard"
    
    elif request.user.role == "center_coordinator":
        back_url = reverse("coordinator_dashboard")
        back_text = "Back to Coordinator Dashboard"
        
    else:
        back_url = reverse("student_dashboard")
        back_text = "Back to Student Dashboard"

    approved_students = [
        item for item in batch.batch_students.all()
        if item.is_approved
    ]

    total_students = len(approved_students)

    total_male = sum(
        1 for item in approved_students
        if item.student.gender and item.student.gender.lower() == "male"
    )

    total_female = sum(
        1 for item in approved_students
        if item.student.gender and item.student.gender.lower() == "female"
    )

    total_sc = sum(
        1 for item in approved_students
        if item.student.category and item.student.category.lower() == "sc"
    )

    total_st = sum(
        1 for item in approved_students
        if item.student.category and item.student.category.lower() == "st"
    )

    total_obc = sum(
        1 for item in approved_students
        if item.student.category and item.student.category.lower() == "obc"
    )

    total_general = sum(
        1 for item in approved_students
        if item.student.category and item.student.category.lower() == "general"
    )

    return render(request, "batches/batch_student_list.html", {
        "batch": batch,
        "batch_students": batch.batch_students.filter(is_approved=True),
        "back_url": back_url,
        "back_text": back_text,
        "total_students": total_students,
        "total_male": total_male,
        "total_female": total_female,
        "total_sc": total_sc,
        "total_st": total_st,
        "total_obc": total_obc,
        "total_general": total_general,
    })

# WHY IS THIS HERE?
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

@login_required
def export_attendance_report(request, batch_id):

    if request.user.role not in ["admin","center_coordinator", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    wb = Workbook()
    ws = wb.active
    ws.title = "Attendance Report"

    ws.append(["Student", "Present", "Absent", "Percentage"])

    records = Attendance.objects.filter(batch_id=batch_id)

    for r in records:
        ws.append([
            r.student.user.full_name.upper(),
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

@login_required
def export_batch_students_csv(request, batch_id):

    batch = get_object_or_404(Batch, id=batch_id)

    batch_students = (
        BatchStudent.objects
        .select_related(
            "student",
            "student__user",
            "batch",
            "batch__course",
            "batch__course__course_type",
            "batch__centre",
        )
        .filter(
            batch=batch,
            is_approved=True,
        )
        .order_by("created_at")
    )

    response = HttpResponse(content_type="text/csv")
    response.write("\ufeff")
    filename = f"{batch.name.replace(' ', '_')}_students.csv"

    response["Content-Disposition"] = (
        f'attachment; filename="{filename}"'
    )

    writer = csv.writer(response)

    writer.writerow([
        "Sl No",
        "Roll Number",
        "Full Name",
        "Email",
        "Phone Number",
        "Aadhaar Number",
        "APAAR ID",
        "Father Name",
        "Mother Name",
        "Date of Birth",
        "Gender",
        "Marital Status",
        "Category",
        "Religion",
        "Institute Name",
        "Department",
        "Highest Qualification",
        "Year Of Passing",
        "Village",
        "Post Office",
        "City",
        "District",
        "State",
        "PIN Code",
        "Photo",
        "Signature",
        "Aadhaar",
        "AAPAR",
        "Course",
        "Course Type",
        "Batch",
        "Training Centre",
        "Registration Date",
    ])

    for index, item in enumerate(batch_students, start=1):

        student = item.student
        user = student.user

        writer.writerow([
            index,
            student.id,
            (user.full_name or "").upper(),
            user.email,
            f'="{student.phone_number}"' if student.phone_number else "",
            f'="{student.aadhar_no}"' if student.aadhar_no else "",
            f'="{student.apaar_id}"' if student.apaar_id else "",
            student.father_name,
            student.mother_name,
            student.dob,
            student.gender,
            student.marital_status,
            student.category,
            student.religion,
            student.institute_name,
            student.department_name,
            student.highest_education,
            student.year_of_passing,
            student.village,
            student.post_office,
            student.city,
            student.district,
            student.state,
            f'="{student.pin_code}"' if student.pin_code else "",
            request.build_absolute_uri(student.photo.url)
            if student.photo else "",
            request.build_absolute_uri(student.signature.url)
            if student.signature else "",
            request.build_absolute_uri(student.aadhar_card.url)
            if student.aadhar_card else "",
            request.build_absolute_uri(student.apaar_card.url)
            if student.apaar_card else "",
            batch.course.name if batch.course else "",
            (
                batch.course.course_type.name
                if batch.course and batch.course.course_type
                else ""
            ),
            batch.name,
            (
                batch.centre.address
                if batch.centre
                else ""
            ),
            item.created_at.strftime("%d-%m-%Y %I:%M %p"),
        ])

    return response

def sql_escape(value):
    if value is None:
        return "NULL"

    value = str(value).replace("\\", "\\\\").replace("'", "\\'")
    return f"'{value}'"


def export_batch_students_sql(request, batch_id):

    batch_students = (
        BatchStudent.objects
        .select_related("student", "student__user", "batch")
        .filter(batch_id=batch_id, is_approved=True)
    )

    response = HttpResponse(content_type="application/sql")
    response["Content-Disposition"] = (
        f'attachment; filename="batch_{batch_id}_students.sql"'
    )

    for item in batch_students:

        student = item.student
        user = getattr(student, "user", None)

        full_name = user.full_name if user else ""
        email = user.email if user else ""

        sql = f"""
INSERT INTO students (
    roll_number,
    full_name,
    email,
    aadhaar_no,
    apaar_id,
    phone_number,
    gender,
    dob,
    category,
    religion,
    institute_name,
    department_name,
    district,
    state,
    pin_code,
    photo,
    signature,
    aadhar_link,
    aapar_link,
    batch_name,
    exported_at
) VALUES (
    {sql_escape(student.id)},
    {sql_escape((user.full_name or "").upper())},
    {sql_escape(email)},
    {sql_escape(student.aadhar_no)},
    {sql_escape(student.apaar_id)},
    {sql_escape(student.phone_number)},
    {sql_escape(student.gender)},
    {sql_escape(student.dob)},
    {sql_escape(student.category)},
    {sql_escape(student.religion)},
    {sql_escape(student.institute_name)},
    {sql_escape(student.department_name)},
    {sql_escape(student.district)},
    {sql_escape(student.state)},
    {sql_escape(student.pin_code)},
    {sql_escape(
        request.build_absolute_uri(student.photo.url)
        if student.photo else None
    )}
    {sql_escape(
        request.build_absolute_uri(student.signature.url)
        if student.signature else None
    )}
    {sql_escape(
        request.build_absolute_uri(student.aadhar_card.url)
        if student.aadhar_card else None
    )}
    {sql_escape(
        request.build_absolute_uri(student.apaar_card.url)
        if student.apaar_card else None
    )}
    {sql_escape(item.batch.name)},
    NOW()
);

"""

        response.write(sql)

    return response

@login_required
def export_attendance_csv(request, batch_id):

    if request.user.role not in ["admin","center_coordinator","teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    batch = get_object_or_404(Batch, id=batch_id)

    attendance_rows = []

    approved_students = (
        BatchStudent.objects
        .select_related("student", "student__user")
        .filter(batch=batch, is_approved=True)
    )

    total_sessions = ClassSession.objects.filter(
        batch=batch
    ).count()

    for item in approved_students:

        student = item.student

        present = Attendance.objects.filter(
            student=student,
            session__batch=batch,
            status="present",
        ).count()

        absent = max(total_sessions - present, 0)

        percentage = (
            round((present / total_sessions) * 100, 2)
            if total_sessions > 0 else 0
        )

        attendance_rows.append({
            "student": student,
            "present": present,
            "absent": absent,
            "percentage": percentage,
        })

    response = HttpResponse(content_type="text/csv")

    response["Content-Disposition"] = (
        f'attachment; filename="{batch.name}_attendance_report.csv"'
    )

    writer = csv.writer(response)

    writer.writerow([
        "SL No",
        "Roll Number",
        "Student Name",
        "Email",
        "Phone",
        "Total Classes",
        "Present",
        "Absent",
        "Attendance Percentage",
    ])

    for index, row in enumerate(attendance_rows, start=1):

        student = row["student"]
        user = getattr(student, "user", None)

        writer.writerow([
            index,

            student.id,

            user.full_name if user else "",
            user.email if user else "",

            f'="{student.phone_number}"'
            if student.phone_number else "",

            total_sessions,

            row["present"],
            row["absent"],

            f"{row['percentage']}%",
        ])

    return response

@login_required
def export_attendance_xlsx(request, batch_id):
    if request.user.role not in ["admin","center_coordinator","teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    batch = get_object_or_404(Batch, id=batch_id, is_approved=True)

    if request.user.role == "teacher":
        teacher = get_object_or_404(TeacherProfile, user=request.user)
        if batch.assigned_teacher != teacher:
            return render(request, "core/unauthorized.html", status=403)

    # All sessions for this batch, in chronological order — these become columns.
    sessions = list(
        ClassSession.objects.filter(batch=batch).order_by("session_date", "session_time")
    )

    approved_students = list(
        BatchStudent.objects
        .filter(batch=batch, is_approved=True)
        .select_related("student", "student__user")
        .order_by("student__id")
    )

    # One query for everyone's attendance → O(1) lookups in the loop.
    attendance_map = {
        (a.student_id, a.session_id): a.status
        for a in Attendance.objects.filter(
            session__batch=batch,
            student__in=[bs.student for bs in approved_students],
        )
    }

    # ---------- workbook setup ----------
    wb = Workbook()
    ws = wb.active
    ws.title = "Attendance"

    bold = Font(bold=True)
    center = Alignment(horizontal="center", vertical="center")
    thin = Side(border_style="thin", color="242424")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    present_fill = PatternFill("solid", fgColor="C6EFCE")  # light green
    absent_fill  = PatternFill("solid", fgColor="FFC7CE")  # light red

    # ---------- header row ----------
    headers = (
        ["Roll No", "Name"]
        + [s.session_date.strftime("%-d/%-m/%y") for s in sessions]
        + ["Present", "Attendance %"]
    )
    ws.append(headers)
    for cell in ws[1]:
        cell.font = bold
        cell.alignment = center
        cell.border = border

    # ---------- per-student rows ----------
    for row_idx, bs in enumerate(approved_students, start=2):
        student = bs.student
        user = getattr(student, "user", None)
        roll = getattr(student, "roll_number", student.id)  # fall back to PK
        name = (user.full_name or "").upper() if user else ""

        present_count = 0
        ws.cell(row=row_idx, column=1, value=roll)
        ws.cell(row=row_idx, column=2, value=name)

        for col_offset, session in enumerate(sessions, start=3):
            status = attendance_map.get((student.id, session.id))
            cell = ws.cell(row=row_idx, column=col_offset)
            if status == "present":
                cell.value = "P"
                cell.fill = present_fill
                present_count += 1
            else:
                cell.value = "A"
                cell.fill = absent_fill
            cell.alignment = center
            cell.border = border

        total = len(sessions)
        pct = round((present_count / total) * 100, 2) if total else 0
        ws.cell(row=row_idx, column=3 + total, value=present_count).alignment = center
        ws.cell(row=row_idx, column=4 + total, value=f"{pct}%").alignment = center

    # ---------- footer rows ----------
    total_row = len(approved_students) + 2
    pct_row = total_row + 1
    ws.cell(row=total_row, column=1, value="Total Students").font = bold
    ws.cell(row=total_row, column=2, value=len(approved_students))

    ws.cell(row=pct_row, column=1, value="Present %").font = bold
    for col_offset, session in enumerate(sessions, start=3):
        present_in_session = sum(
            1 for bs in approved_students
            if attendance_map.get((bs.student.id, session.id)) == "present"
        )
        n = len(approved_students)
        pct = round((present_in_session / n) * 100) if n else 0
        c = ws.cell(row=pct_row, column=col_offset, value=f"{pct}%")
        c.alignment = center
        c.font = bold

    # ---------- column widths ----------
    ws.column_dimensions["A"].width = 14   # Roll No
    ws.column_dimensions["B"].width = 25   # Name
    for i in range(3, 3 + len(sessions)):  # date columns: narrow
        ws.column_dimensions[get_column_letter(i)].width = 9
    ws.column_dimensions[get_column_letter(3 + len(sessions))].width = 10  # Present
    ws.column_dimensions[get_column_letter(4 + len(sessions))].width = 14  # %

    # Keep header row + Roll/Name visible while scrolling across dates.
    ws.freeze_panes = "C2"

    # ---------- response ----------
    buf = BytesIO()
    wb.save(buf)
    response = HttpResponse(
        buf.getvalue(),
        content_type=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
    )
    response["Content-Disposition"] = (
        f'attachment; filename="{batch.name}_attendance_detailed.xlsx"'
    )
    return response

@login_required
def batch_attendance_report_detailed(request, batch_id):
    if request.user.role not in ["admin","center_coordinator","teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    batch = get_object_or_404(
        Batch.objects.select_related(
            "course",
            "course__course_type",
            "assigned_teacher",
            "assigned_teacher__user",
        ),
        id=batch_id,
        is_approved=True,
    )

    if request.user.role == "teacher":
        teacher = get_object_or_404(TeacherProfile, user=request.user)
        if batch.assigned_teacher != teacher:
            return render(request, "core/unauthorized.html", status=403)

    sessions = list(
        ClassSession.objects.filter(batch=batch).order_by("session_date", "session_time")
    )

    approved_students = list(
        BatchStudent.objects
        .filter(batch=batch, is_approved=True)
        .select_related("student", "student__user")
        .order_by("status","student__id")
    )

    attendance_map = {
        (a.student_id, a.session_id): a.status
        for a in Attendance.objects.filter(
            session__batch=batch,
            student__in=[bs.student for bs in approved_students],
        )
    }

    matrix_rows = []
    total_sessions = len(sessions)

    for bs in approved_students:
        student = bs.student
        user = getattr(student, "user", None)
        student_status = bs.status.lower()

        cells = []
        present_count = 0
        for session in sessions:
            status = attendance_map.get((student.id, session.id))
            if status == "present":
                cells.append({"status": "P", "css": "present"})
                present_count += 1
            elif status == "absent":
                cells.append({"status": "A", "css": "absent"})
            else:
                cells.append({"status": "A", "css": "absent"})

        percentage = round((present_count / total_sessions) * 100, 2) if total_sessions else 0
        matrix_rows.append({
            "roll": getattr(student, "roll_number", student.id),
            "name": user.full_name if user else "",
            "cells": cells,
            "present": present_count,
            "percentage": percentage,
            "student_status": student_status,
        })

    # Per-session present % (footer)
    n_students = len(approved_students)
    session_stats = []
    for session in sessions:
        present_in_session = sum(
            1 for bs in approved_students
            if attendance_map.get((bs.student.id, session.id)) == "present"
        )
        pct = round((present_in_session / n_students) * 100) if n_students else 0
        session_stats.append(pct)

    

    return render(
        request,
        "batches/batch_attendance_report_extended.html",
        {
            "batch": batch,
            "sessions": sessions,
            "matrix_rows": matrix_rows,
            "session_stats": session_stats,
            "total_sessions": total_sessions,
            "total_students": n_students,
        },
    )


""" ==== DRUBA UPDATED CODE ==== """
REGISTRATION_TEMPLATE = "batches/student_registration_form.html"


def _registration_context(*, batch, email, public_mode, manual_mode):
    return {
        "batch": batch,
        "email": email,
        "public_mode": public_mode,
        "manual_mode": manual_mode,
    }


def _render_registration_form(request, *, batch, email, public_mode, manual_mode):
    return render(
        request,
        REGISTRATION_TEMPLATE,
        _registration_context(
            batch=batch,
            email=email,
            public_mode=public_mode,
            manual_mode=manual_mode,
        ),
    )


def _registration_error(request, *, batch, email, public_mode, manual_mode, message):
    messages.error(request, message)
    return _render_registration_form(
        request,
        batch=batch,
        email=email,
        public_mode=public_mode,
        manual_mode=manual_mode,
    )


def _extract_student_form_data(request, include_password=False):
    data = {
        "full_name": request.POST.get("full_name", "").strip(),
        "phone_number": request.POST.get("phone_number", "").strip(),
        "aadhar_no": request.POST.get("aadhar_no", "").strip() or None,
        "pin_code": request.POST.get("pin_code", "").strip() or None,
        "father_name": request.POST.get("father_name", "").strip() or None,
        "mother_name": request.POST.get("mother_name", "").strip() or None,
        "dob": request.POST.get("dob") or None,
        "gender": request.POST.get("gender") or None,
        "marital_status": request.POST.get("marital_status") or None,
        "category": request.POST.get("category") or None,
        "religion": request.POST.get("religion") or None,
        "apaar_id": request.POST.get("apaar_id", "").strip() or None,
        "institute_name": request.POST.get("institute_name", "").strip() or None,
        "department_name": request.POST.get("department_name", "").strip() or None,
        "highest_education": request.POST.get("highest_education", "").strip() or None,
        "year_of_passing": request.POST.get("year_of_passing", "").strip(),
        "village": request.POST.get("village", "").strip() or None,
        "post_office": request.POST.get("post_office", "").strip() or None,
        "city": request.POST.get("city", "").strip() or None,
        "district": request.POST.get("district", "").strip() or None,
        "state": request.POST.get("state", "").strip() or None,
    }

    if include_password:
        data["password"] = request.POST.get("password", "")
        data["confirm_password"] = request.POST.get("confirm_password", "")

    return data


def _apply_student_profile_from_data(student_profile, data):
    student_profile.full_name = data["full_name"]
    student_profile.father_name = data["father_name"]
    student_profile.mother_name = data["mother_name"]
    student_profile.dob = data["dob"]
    student_profile.gender = data["gender"]
    student_profile.marital_status = data["marital_status"]
    student_profile.category = data["category"]
    student_profile.religion = data["religion"]
    student_profile.phone_number = data["phone_number"]
    student_profile.aadhar_no = data["aadhar_no"]
    student_profile.apaar_id = data["apaar_id"]
    student_profile.institute_name = data["institute_name"]
    student_profile.department_name = data["department_name"]
    student_profile.highest_education = data["highest_education"]
    student_profile.year_of_passing = int(data["year_of_passing"]) if data["year_of_passing"] else None
    student_profile.village = data["village"]
    student_profile.post_office = data["post_office"]
    student_profile.city = data["city"]
    student_profile.district = data["district"]
    student_profile.state = data["state"]
    student_profile.pin_code = data["pin_code"]


def _batch_student_exists_for_email(batch, email):
    return BatchStudent.objects.filter(
        batch=batch,
        student__user__email=email
    ).exists()

@login_required
def manual_register_student_form(request, batch_id):
    batch = get_object_or_404(
        Batch.objects.select_related("assigned_teacher", "assigned_teacher__user"),
        id=batch_id
    )

    if not can_manage_batch(request.user, batch):
        return HttpResponseForbidden("You are not allowed to add students.")

    if not batch.is_approved:
        messages.error(request, "This batch is not approved yet.")
        return redirect_dashboard(request.user)

    session_batch_id = request.session.get("manual_reg_batch_id")
    email = request.session.get("manual_reg_email")

    if email and is_batch_assigned_teacher_email(batch, email):
        clear_manual_registration_session(request)
        messages.error(request, "Assigned teacher cannot be registered or linked as a student in this batch.")
        return redirect("manual_register_student", batch_id=batch.id)

    if session_batch_id != batch.id or not email:
        messages.error(request, "Manual registration session expired. Please enter email again.")
        return redirect("manual_register_student", batch_id=batch.id)

    existing_profile = (
        StudentProfile.objects
        .select_related("user")
        .filter(user__email=email)
        .first()
    )

    if existing_profile:
        if batch.assigned_teacher and existing_profile.user == batch.assigned_teacher.user:
            clear_manual_registration_session(request)
            messages.error(request, "Assigned teacher cannot be linked as a student in this batch.")
            return redirect("manual_register_student", batch_id=batch.id)

        BatchStudent.objects.get_or_create(
            batch=batch,
            student=existing_profile,
            defaults={"registration_link": None, "is_approved": True},
        )
        clear_manual_registration_session(request)
        messages.info(request, "This student already exists. You can update their details here.")
        return redirect("edit_batch_student", batch_id=batch.id, student_id=existing_profile.id)

    if request.method == "POST":
        data = _extract_student_form_data(request)

        if not data["full_name"] or not data["phone_number"]:
            return _registration_error(
                request,
                batch=batch,
                email=email,
                public_mode=False,
                manual_mode=True,
                message="Full name and phone number are required.",
            )

        if data["aadhar_no"] and (not data["aadhar_no"].isdigit() or len(data["aadhar_no"]) != 12):
            return _registration_error(
                request,
                batch=batch,
                email=email,
                public_mode=False,
                manual_mode=True,
                message="Aadhaar number must be 12 digits.",
            )

        if data["pin_code"] and (not data["pin_code"].isdigit() or len(data["pin_code"]) != 6):
            return _registration_error(
                request,
                batch=batch,
                email=email,
                public_mode=False,
                manual_mode=True,
                message="PIN code must be 6 digits.",
            )

        if _batch_student_exists_for_email(batch, email):
            return _registration_error(
                request,
                batch=batch,
                email=email,
                public_mode=False,
                manual_mode=True,
                message="This student is already registered in this batch.",
            )

        random_password = get_random_string(length=10)
        created_user = False

        try:
            with transaction.atomic():
                user = User.objects.filter(email=email).first()

                if user is None:
                    user = User.objects.create_user(
                        email=email,
                        password=random_password,
                        full_name=data["full_name"],
                        role="student",
                        is_active=True,
                    )
                    created_user = True
                else:
                    if batch.assigned_teacher and user == batch.assigned_teacher.user:
                        raise ValidationError("Assigned teacher cannot be registered as a student in this batch.")

                    user.full_name = data["full_name"]
                    if user.role not in ["admin", "teacher"]:
                        user.role = "student"
                    user.save()

                student_profile, _ = StudentProfile.objects.get_or_create(user=user)
                _apply_student_profile_from_data(student_profile, data)

                student_profile.save()

                BatchStudent.objects.create(
                    batch=batch,
                    student=student_profile,
                    registration_link=None,
                    is_approved=True,
                )

        except ValidationError as e:
            return _registration_error(
                request,
                batch=batch,
                email=email,
                public_mode=False,
                manual_mode=True,
                message=e.message,
            )

        except IntegrityError as e:
            msg = str(e).lower()
            if "aadhar" in msg or "aadhaar" in msg:
                error_message = "This Aadhaar number is already registered to another student."
            elif "email" in msg:
                error_message = "A user with this email already exists."
            else:
                error_message = "Could not save student. Please check the entered details."

            return _registration_error(
                request,
                batch=batch,
                email=email,
                public_mode=False,
                manual_mode=True,
                message=error_message,
            )

        if created_user:
            send_html_email(
                subject="Student Account Created",
                template="emails/account_created.html",
                context={
                    "full_name": data["full_name"],
                    "email": email,
                    "temporary_password": random_password,
                },
                recipient=email,
                fail_silently=True,
            )

        clear_manual_registration_session(request)

        if created_user:
            messages.success(request, "Student profile created, linked with batch, and temporary password sent by email.")
        else:
            messages.success(request, "Student profile updated and linked with batch.")

        return redirect_dashboard(request.user)

    return _render_registration_form(
        request,
        batch=batch,
        email=email,
        public_mode=False,
        manual_mode=True,
    )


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
            {"batch": batch}
        )

    email = request.session.get("student_reg_email")
    verified = request.session.get("student_reg_verified")
    saved_token = request.session.get("student_reg_token")

    if not email or not verified or saved_token != str(token):
        messages.error(request, "Email OTP verification is required before registration.")
        return redirect("student_email_otp_entry", token=token)

    if is_batch_assigned_teacher_email(batch, email):
        clear_student_registration_session(request)
        messages.error(request, "Assigned teacher email cannot be registered as a student in this batch.")
        return redirect("student_email_otp_entry", token=token)

    if request.method == "POST":
        data = _extract_student_form_data(request, include_password=True)

        if not data["full_name"] or not data["phone_number"]:
            return _registration_error(
                request,
                batch=batch,
                email=email,
                public_mode=True,
                manual_mode=False,
                message="Full name and phone number are required.",
            )

        if not data["password"] or not data["confirm_password"]:
            return _registration_error(
                request,
                batch=batch,
                email=email,
                public_mode=True,
                manual_mode=False,
                message="Password and confirm password are required.",
            )

        if data["password"] != data["confirm_password"]:
            return _registration_error(
                request,
                batch=batch,
                email=email,
                public_mode=True,
                manual_mode=False,
                message="Password and confirm password do not match.",
            )

        if data["aadhar_no"] and (not data["aadhar_no"].isdigit() or len(data["aadhar_no"]) != 12):
            return _registration_error(
                request,
                batch=batch,
                email=email,
                public_mode=True,
                manual_mode=False,
                message="Aadhaar number must be 12 digits.",
            )

        if data["pin_code"] and (not data["pin_code"].isdigit() or len(data["pin_code"]) != 6):
            return _registration_error(
                request,
                batch=batch,
                email=email,
                public_mode=True,
                manual_mode=False,
                message="PIN code must be 6 digits.",
            )

        if _batch_student_exists_for_email(batch, email):
            return _registration_error(
                request,
                batch=batch,
                email=email,
                public_mode=True,
                manual_mode=False,
                message="This student is already registered in this batch.",
            )

        try:
            with transaction.atomic():
                user = User.objects.filter(email=email).first()

                if user is None:
                    user = User.objects.create_user(
                        email=email,
                        password=data["password"],
                        full_name=data["full_name"],
                        role="student",
                        is_active=True,
                    )
                else:
                    user.full_name = data["full_name"]
                    if user.role not in ["admin", "teacher"]:
                        user.role = "student"
                    user.set_password(data["password"])
                    user.save()

                student_profile, _ = StudentProfile.objects.get_or_create(user=user)
                _apply_student_profile_from_data(student_profile, data)

                student_profile.save()

                BatchStudent.objects.create(
                    batch=batch,
                    student=student_profile,
                    registration_link=reg_link,
                    is_approved=False,
                )

                # Sending notification to the teacher
                teacher_user = batch.assigned_teacher.user if batch.assigned_teacher else None
                if teacher_user:
                    full_name = data["full_name"]
                    batch_name = getattr(batch, "name", "your batch")
                    transaction.on_commit(
                        lambda: send_push_to_user(
                            teacher_user,
                            title="New student registration",
                            body=f"{full_name} registered for {batch_name}. Approval pending.",
                            url="/student-approvals/live/",
                        )
                    )

        except ValidationError as e:
            return _registration_error(
                request,
                batch=batch,
                email=email,
                public_mode=True,
                manual_mode=False,
                message=e.message,
            )

        except IntegrityError as e:
            msg = str(e).lower()
            if "aadhar" in msg or "aadhaar" in msg:
                error_message = "This Aadhaar number is already registered to another student."
            elif "email" in msg:
                error_message = "A user with this email already exists."
            else:
                error_message = "Could not save student. Please check the entered details."

            return _registration_error(
                request,
                batch=batch,
                email=email,
                public_mode=True,
                manual_mode=False,
                message=error_message,
            )

        clear_student_registration_session(request)

        return render(
            request,
            "batches/registration_success.html",
            {
                "batch": batch,
                "message": "Registration submitted. Approval is pending."
            }
        )

    return _render_registration_form(
        request,
        batch=batch,
        email=email,
        public_mode=True,
        manual_mode=False,
    )


@login_required
def check_aadhar_exists(request):

    aadhar_no = request.GET.get("aadhar_no", "").strip()

    if not aadhar_no:
        return JsonResponse({
            "exists": False
        })

    if not aadhar_no.isdigit() or len(aadhar_no) != 12:
        return JsonResponse({
            "exists": False,
            "invalid": True,
            "message": "Aadhaar number must be 12 digits."
        })

    exists = StudentProfile.objects.filter(
        aadhar_no=aadhar_no
    ).exists()

    return JsonResponse({
        "exists": exists
    })

COMPLETE_PROFILE_TEMPLATE = "batches/complete_profile.html"
DOC_FIELDS = ("photo", "signature", "aadhar_card", "apaar_card","latest_marksheet", "caste_certificate")

@login_required
def complete_profile(request):

    profile, _ = StudentProfile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        errors = []

        for field_name in DOC_FIELDS:
            uploaded = request.FILES.get(field_name)
            if not uploaded:
                continue
            try:
                saved_path = process_uploaded_document(
                    uploaded_file=uploaded,
                    doc_type=field_name,
                    full_name=profile.full_name or request.user.full_name,
                    aadhar_no=profile.aadhar_no,
                    old_file=getattr(profile, field_name) or None,
                )
                setattr(profile, field_name, saved_path)
            except ValidationError as e:
                errors.append(f"{field_name.replace('_', ' ').title()}: {e.message}")

        profile.save()  # persist whichever uploads succeeded

        for err in errors:
            messages.error(request, err)

        if errors:
            return render(request, COMPLETE_PROFILE_TEMPLATE, {"profile": profile})

        if profile.is_profile_complete():
            messages.success(request, "Profile completed!")
            return redirect_dashboard(request.user)

        messages.info(request, "Please upload the remaining documents.")
        
    return render(request, COMPLETE_PROFILE_TEMPLATE, {"profile": profile})

def media_auth(request):

    if not request.user.is_authenticated:
        return HttpResponse(status=401)

    return HttpResponse(status=200)

from core.forms import ComposeEmailForm
from core.utils.email import send_custom_email


@login_required
def compose_email_batch(request, batch_id):
    batch = get_object_or_404(Batch, id=batch_id)

    if not can_manage_batch(request.user, batch):
        return HttpResponseForbidden("You are not allowed to email this batch.")

    qs = batch.batch_students.filter(is_approved=True)

    raw_ids = request.GET.get("student_ids") or request.POST.get("student_ids")
    selected_ids = [int(x) for x in raw_ids.split(",") if x.strip().isdigit()] if raw_ids else []
    if selected_ids:
        qs = qs.filter(student__id__in=selected_ids)   # stays scoped to this batch — safe

    recipients = list(
        qs.values_list("student__user__email", flat=True).distinct()
    )
    recipients = [e for e in recipients if e]

    teacher_email = (
        batch.assigned_teacher.user.email
        if batch.assigned_teacher and batch.assigned_teacher.user
        else None
    )

    next_url = (
        request.GET.get("next")
        or request.POST.get("next")
        or request.META.get("HTTP_REFERER")
        or "/"
    )

    if request.method == "POST":
        form = ComposeEmailForm(request.POST, request.FILES)
        if form.is_valid():
            subject     = form.cleaned_data["subject"]
            body        = form.cleaned_data["body"]
            attachments = form.cleaned_data.get("attachments")

            sent = send_custom_email(
                subject=subject,
                body=body,
                recipients=recipients,
                attachments=attachments,
            )

            # separate, clearly-labelled copy for the teacher
            if teacher_email and recipients:
                note = (
                    f"You're receiving this as the teacher of {batch.name}. "
                    f"It was sent to {len(recipients)} student(s) — no action needed "
                    f"unless the message itself asks for something.\n"
                    f"{'—' * 30}\n\n"
                )

                if attachments:
                    for f in attachments:
                        try:
                            f.seek(0)
                        except Exception:
                            pass

                try:
                    send_custom_email(
                        subject=f"[Teacher copy] {subject}",
                        body=note + body,
                        recipients=[teacher_email],
                        attachments=attachments,
                    )
                except Exception:
                    pass

            if sent:
                messages.success(request, f"Email sent to {len(recipients)} student(s).")
            else:
                messages.error(request, "No approved students with an email address in this batch.")
            return redirect(next_url)
    else:
        form = ComposeEmailForm()

    if selected_ids:
        heading = f"Email {len(recipients)} selected student(s) — {batch.name}"
        recipients_display = f"{len(recipients)} selected student(s) in {batch.name}"
    else:
        heading = f"Email all students — {batch.name}"
        recipients_display = f"{len(recipients)} student(s) in {batch.name}"

    return render(request, "core/compose_email.html", {
        "form": form,
        "heading": heading,
        "recipients_display": recipients_display,
        "next_url": next_url,
        "student_ids": raw_ids or "",   # NEW: re-emit so the subset survives POST
    })