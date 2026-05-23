from django.db import transaction, IntegrityError
from django.contrib import messages
from django.shortcuts import render

from accounts.models import User
from students.models import StudentProfile, BatchStudent

# adjust imports
from .utils import process_uploaded_photo


FORM_TEMPLATE = "batches/student_registration_form.html"


def render_registration_form(
    request,
    batch,
    email,
    public_mode,
    manual_mode,
):
    return render(
        request,
        FORM_TEMPLATE,
        {
            "batch": batch,
            "email": email,
            "public_mode": public_mode,
            "manual_mode": manual_mode,
        }
    )


def render_registration_error(
    request,
    batch,
    email,
    message,
    public_mode,
    manual_mode,
):
    messages.error(request, message)

    return render_registration_form(
        request=request,
        batch=batch,
        email=email,
        public_mode=public_mode,
        manual_mode=manual_mode,
    )


def validate_basic_registration_data(
    *,
    full_name,
    phone_number,
    aadhar_no,
    pin_code,
    password=None,
    confirm_password=None,
):
    if not full_name or not phone_number:
        return "Full name and phone number are required."

    if password is not None:

        if not password or not confirm_password:
            return "Password and confirm password are required."

        if password != confirm_password:
            return "Password and confirm password do not match."

    if aadhar_no:

        if not aadhar_no.isdigit() or len(aadhar_no) != 12:
            return "Aadhaar number must be 12 digits."

    if pin_code:

        if not pin_code.isdigit() or len(pin_code) != 6:
            return "PIN code must be 6 digits."

    return None


def assign_student_profile_data(student_profile, request, full_name, phone_number, aadhar_no, pin_code):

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

    student_profile.institute_name = request.POST.get("institute_name", "").strip() or None

    student_profile.highest_education = request.POST.get(
        "highest_education",
        ""
    ).strip() or None

    yop = request.POST.get("year_of_passing", "").strip()

    student_profile.year_of_passing = int(yop) if yop else None

    student_profile.village = request.POST.get("village", "").strip() or None
    student_profile.post_office = request.POST.get("post_office", "").strip() or None
    student_profile.city = request.POST.get("city", "").strip() or None
    student_profile.district = request.POST.get("district", "").strip() or None
    student_profile.state = request.POST.get("state", "").strip() or None

    student_profile.pin_code = pin_code


def process_student_photo(
    *,
    photo,
    full_name,
    aadhar_no,
    old_photo=None,
):
    if not photo:
        return None

    return process_uploaded_photo(
        photo=photo,
        full_name=full_name,
        aadhar_no=aadhar_no,
        old_photo=old_photo,
    )