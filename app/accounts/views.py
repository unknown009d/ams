import random
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core.mail import send_mail
from django.shortcuts import render, redirect
from django.utils import timezone
from .models import CenterCoordinatorProfile
from .models import User
from batches.models import Centre  
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from core.utils.email import send_html_email

AUTH_BACKEND = "django.contrib.auth.backends.ModelBackend"

OTP_EXPIRY_SECONDS = 120
MAX_OTP_SENDS = 3
MAX_OTP_ATTEMPTS_PER_OTP = 3
MAX_PASSWORD_ATTEMPTS = 5

FIRST_BLOCK_SECONDS = 300
SECOND_BLOCK_SECONDS = 600


def get_block_seconds(block_count):
    if block_count <= 0:
        return FIRST_BLOCK_SECONDS
    return SECOND_BLOCK_SECONDS


def is_blocked(request, key):
    blocked_until = request.session.get(key)

    if not blocked_until:
        return False, 0

    blocked_until_time = timezone.datetime.fromisoformat(blocked_until)

    if timezone.now() >= blocked_until_time:
        request.session.pop(key, None)
        return False, 0

    remaining = int((blocked_until_time - timezone.now()).total_seconds())
    return True, remaining


def apply_block(request, block_key, block_count_key):
    block_count = request.session.get(block_count_key, 0)
    block_seconds = get_block_seconds(block_count)

    blocked_until = timezone.now() + timedelta(seconds=block_seconds)

    request.session[block_key] = blocked_until.isoformat()
    request.session[block_count_key] = block_count + 1

    return block_seconds


def get_otp_remaining_seconds(request):
    expires_at = request.session.get("login_otp_expires_at")

    if not expires_at:
        return 0

    expiry_time = timezone.datetime.fromisoformat(expires_at)
    remaining = int((expiry_time - timezone.now()).total_seconds())

    if remaining < 0:
        return 0

    return remaining


def clear_login_otp_session(request):
    request.session.pop("login_otp_email", None)
    request.session.pop("login_otp", None)
    request.session.pop("login_otp_expires_at", None)
    request.session.pop("login_otp_attempts", None)


def signin_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard_redirect")

    login_method = request.GET.get("method")

    if login_method not in ["otp", "password"]:
        login_method = "otp"

    otp_blocked, otp_block_remaining = is_blocked(request, "otp_blocked_until")
    password_blocked, password_block_remaining = is_blocked(request, "password_blocked_until")

    if request.method == "POST":
        action = request.POST.get("action")
        email = request.POST.get("email", "").strip().lower()

        if not email:
            return render(request, "batches/student_email_otp.html", {
                "page_mode": "signin",
                "login_method": login_method,
                "show_otp": False,
                "error": "Please enter your email address.",
            })

        if action == "password_login":
            password_blocked, password_block_remaining = is_blocked(request, "password_blocked_until")

            if password_blocked:
                return render(request, "batches/student_email_otp.html", {
                    "page_mode": "signin",
                    "login_method": "password",
                    "email": email,
                    "show_otp": False,
                    "error": "Password login is temporarily blocked.",
                    "block_remaining_seconds": password_block_remaining,
                })

            password_attempts = request.session.get("password_attempts", 0)
            password = request.POST.get("password", "")

            user = authenticate(request, username=email, password=password)

            if user is None:
                password_attempts += 1
                request.session["password_attempts"] = password_attempts

                if password_attempts >= MAX_PASSWORD_ATTEMPTS:
                    block_seconds = apply_block(
                        request,
                        "password_blocked_until",
                        "password_block_count"
                    )
                    request.session["password_attempts"] = 0

                    return render(request, "batches/student_email_otp.html", {
                        "page_mode": "signin",
                        "login_method": "password",
                        "email": email,
                        "show_otp": False,
                        "error": "Maximum password attempts reached. Password login is blocked.",
                        "block_remaining_seconds": block_seconds,
                    })

                remaining_attempts = MAX_PASSWORD_ATTEMPTS - password_attempts

                return render(request, "batches/student_email_otp.html", {
                    "page_mode": "signin",
                    "login_method": "password",
                    "email": email,
                    "show_otp": False,
                    "error": f"Invalid email or password. Remaining attempts: {remaining_attempts}",
                })

            request.session.pop("password_attempts", None)
            request.session.pop("password_blocked_until", None)
            request.session.pop("password_block_count", None)

            login(request, user)
            return redirect("dashboard_redirect")

        if action == "send_login_otp":
            otp_blocked, otp_block_remaining = is_blocked(request, "otp_blocked_until")

            if otp_blocked:
                return render(request, "batches/student_email_otp.html", {
                    "page_mode": "signin",
                    "login_method": "otp",
                    "email": email,
                    "show_otp": False,
                    "error": "OTP login is temporarily blocked.",
                    "block_remaining_seconds": otp_block_remaining,
                })

            current_remaining = get_otp_remaining_seconds(request)
            existing_otp = request.session.get("login_otp")
            existing_email = request.session.get("login_otp_email")

            if existing_otp and existing_email == email and current_remaining > 0:
                return render(request, "batches/student_email_otp.html", {
                    "page_mode": "signin",
                    "login_method": "otp",
                    "email": email,
                    "show_otp": True,
                    "error": "Please wait for the current OTP to expire before resending.",
                    "otp_remaining_seconds": current_remaining,
                    "otp_send_count": request.session.get("login_otp_send_count", 1),
                    "max_otp_sends": MAX_OTP_SENDS,
                    "otp_attempt_count": request.session.get("login_otp_attempts", 0),
                    "max_otp_attempts": MAX_OTP_ATTEMPTS_PER_OTP,
                    "otp_input_blocked": request.session.get("login_otp_attempts", 0) >= MAX_OTP_ATTEMPTS_PER_OTP,
                })

            otp_send_count = request.session.get("login_otp_send_count", 0)

            if otp_send_count >= MAX_OTP_SENDS:
                block_seconds = apply_block(
                    request,
                    "otp_blocked_until",
                    "otp_block_count"
                )

                request.session["login_otp_send_count"] = 0
                clear_login_otp_session(request)

                return render(request, "batches/student_email_otp.html", {
                    "page_mode": "signin",
                    "login_method": "otp",
                    "email": email,
                    "show_otp": False,
                    "error": "Maximum OTP resend limit reached. OTP login is blocked.",
                    "block_remaining_seconds": block_seconds,
                })

            user = User.objects.filter(email=email).first()

            if not user:
                return render(request, "batches/student_email_otp.html", {
                    "page_mode": "signin",
                    "login_method": "otp",
                    "email": email,
                    "show_otp": False,
                    "error": "No account found with this email.",
                })

            otp = str(random.randint(100000, 999999))
            expires_at = timezone.now() + timedelta(seconds=OTP_EXPIRY_SECONDS)

            request.session["login_otp_email"] = email
            request.session["login_otp"] = otp
            request.session["login_otp_expires_at"] = expires_at.isoformat()
            request.session["login_otp_attempts"] = 0
            request.session["login_otp_send_count"] = otp_send_count + 1

            send_html_email(
                subject="Your Login OTP",
                template="emails/otp_login.html",
                context={"otp": otp, "valid_minutes": 2},
                recipient=email,
            )
            
            return render(request, "batches/student_email_otp.html", {
                "page_mode": "signin",
                "login_method": "otp",
                "email": email,
                "show_otp": True,
                "message": "OTP has been sent to your email. Please check spam (if not recieved)",
                "otp_remaining_seconds": OTP_EXPIRY_SECONDS,
                "otp_send_count": request.session["login_otp_send_count"],
                "max_otp_sends": MAX_OTP_SENDS,
                "otp_attempt_count": 0,
                "max_otp_attempts": MAX_OTP_ATTEMPTS_PER_OTP,
                "otp_input_blocked": False,
            })

        if action == "verify_login_otp":
            otp_blocked, otp_block_remaining = is_blocked(request, "otp_blocked_until")

            if otp_blocked:
                return render(request, "batches/student_email_otp.html", {
                    "page_mode": "signin",
                    "login_method": "otp",
                    "email": email,
                    "show_otp": False,
                    "error": "OTP login is temporarily blocked.",
                    "block_remaining_seconds": otp_block_remaining,
                })

            entered_otp = request.POST.get("otp", "").strip()

            saved_email = request.session.get("login_otp_email")
            saved_otp = request.session.get("login_otp")
            otp_remaining_seconds = get_otp_remaining_seconds(request)
            otp_send_count = request.session.get("login_otp_send_count", 0)
            otp_attempt_count = request.session.get("login_otp_attempts", 0)

            if not saved_email or not saved_otp:
                return render(request, "batches/student_email_otp.html", {
                    "page_mode": "signin",
                    "login_method": "otp",
                    "email": email,
                    "show_otp": False,
                    "error": "Please request OTP first.",
                })

            if otp_remaining_seconds <= 0:
                request.session.pop("login_otp", None)
                request.session.pop("login_otp_expires_at", None)
                request.session.pop("login_otp_attempts", None)

                return render(request, "batches/student_email_otp.html", {
                    "page_mode": "signin",
                    "login_method": "otp",
                    "email": saved_email,
                    "show_otp": True,
                    "error": "OTP expired. Please resend OTP.",
                    "otp_remaining_seconds": 0,
                    "otp_send_count": otp_send_count,
                    "max_otp_sends": MAX_OTP_SENDS,
                    "otp_attempt_count": MAX_OTP_ATTEMPTS_PER_OTP,
                    "max_otp_attempts": MAX_OTP_ATTEMPTS_PER_OTP,
                    "otp_input_blocked": True,
                })

            if otp_attempt_count >= MAX_OTP_ATTEMPTS_PER_OTP:
                return render(request, "batches/student_email_otp.html", {
                    "page_mode": "signin",
                    "login_method": "otp",
                    "email": saved_email,
                    "show_otp": True,
                    "error": "Maximum OTP attempts reached for this OTP. Please wait and resend OTP.",
                    "otp_remaining_seconds": otp_remaining_seconds,
                    "otp_send_count": otp_send_count,
                    "max_otp_sends": MAX_OTP_SENDS,
                    "otp_attempt_count": otp_attempt_count,
                    "max_otp_attempts": MAX_OTP_ATTEMPTS_PER_OTP,
                    "otp_input_blocked": True,
                })

            if email != saved_email:
                return render(request, "batches/student_email_otp.html", {
                    "page_mode": "signin",
                    "login_method": "otp",
                    "email": saved_email,
                    "show_otp": True,
                    "error": "Email does not match OTP request.",
                    "otp_remaining_seconds": otp_remaining_seconds,
                    "otp_send_count": otp_send_count,
                    "max_otp_sends": MAX_OTP_SENDS,
                    "otp_attempt_count": otp_attempt_count,
                    "max_otp_attempts": MAX_OTP_ATTEMPTS_PER_OTP,
                    "otp_input_blocked": False,
                })

            if entered_otp != saved_otp:
                otp_attempt_count += 1
                request.session["login_otp_attempts"] = otp_attempt_count

                otp_input_blocked = otp_attempt_count >= MAX_OTP_ATTEMPTS_PER_OTP

                if otp_input_blocked:
                    error_message = "Maximum OTP attempts reached for this OTP. Please wait and resend OTP."
                else:
                    remaining_attempts = MAX_OTP_ATTEMPTS_PER_OTP - otp_attempt_count
                    error_message = f"Invalid OTP. Remaining attempts for this OTP: {remaining_attempts}"

                return render(request, "batches/student_email_otp.html", {
                    "page_mode": "signin",
                    "login_method": "otp",
                    "email": saved_email,
                    "show_otp": True,
                    "error": error_message,
                    "otp_remaining_seconds": otp_remaining_seconds,
                    "otp_send_count": otp_send_count,
                    "max_otp_sends": MAX_OTP_SENDS,
                    "otp_attempt_count": otp_attempt_count,
                    "max_otp_attempts": MAX_OTP_ATTEMPTS_PER_OTP,
                    "otp_input_blocked": otp_input_blocked,
                })

            user = User.objects.filter(email=saved_email).first()

            if not user:
                return render(request, "batches/student_email_otp.html", {
                    "page_mode": "signin",
                    "login_method": "otp",
                    "show_otp": False,
                    "error": "Account not found.",
                })

            login(request, user, backend=AUTH_BACKEND)

            clear_login_otp_session(request)
            request.session.pop("login_otp_send_count", None)
            request.session.pop("otp_blocked_until", None)
            request.session.pop("otp_block_count", None)
            request.session.pop("password_attempts", None)

            return redirect("dashboard_redirect")

        return render(request, "batches/student_email_otp.html", {
            "page_mode": "signin",
            "login_method": login_method,
            "email": email,
            "show_otp": False,
            "error": "Invalid login request.",
        })

    return render(request, "batches/student_email_otp.html", {
        "page_mode": "signin",
        "login_method": login_method,
        "show_otp": False,
        "otp_blocked": otp_blocked,
        "password_blocked": password_blocked,
        "block_remaining_seconds": otp_block_remaining if login_method == "otp" else password_block_remaining,
        "otp_send_count": request.session.get("login_otp_send_count", 0),
        "max_otp_sends": MAX_OTP_SENDS,
    })


def signout_view(request):
    logout(request)
    return redirect("signin")


@login_required
def dashboard_redirect(request):

    if request.user.role == "admin":
        return redirect("admin_dashboard")

    elif request.user.role == "teacher":
        return redirect("teacher_dashboard")

    elif request.user.role == "student":
        return redirect("student_dashboard")

    elif request.user.role == "center_coordinator":
        return redirect("coordinator_dashboard")

    return redirect("login")

def create_center_coordinator(request):

    if request.user.role != "admin":
        return HttpResponseForbidden()

    centres = Centre.objects.all()
    coordinators = CenterCoordinatorProfile.objects.select_related("user").prefetch_related("centres")

    if request.method == "POST":

        email = request.POST.get("email")
        name = request.POST.get("name")
        password = request.POST.get("password")
        centres_selected = request.POST.getlist("centres")

        if not email:
            return HttpResponse("Email missing", status=400)

        user = User.objects.filter(email=email).first()

        if not user:
            if not name or not password:
                return HttpResponse("Name/password missing", status=400)

            user = User.objects.create_user(
                email=email,
                password=password,
                full_name=name
            )
            user.role = "center_coordinator"
            user.save()
        profile, _ = CenterCoordinatorProfile.objects.get_or_create(user=user)
        profile.centres.set(centres_selected)

        return redirect("create_center_coordinator")

    return render(request, "core/create_coordinator.html", {
        "centres": centres,
        "coordinators": coordinators
    })

def check_email(request):
    email = request.GET.get("email")

    if not email:
        return JsonResponse({"exists": False})

    user = User.objects.filter(email=email).first()

    if not user:
        return JsonResponse({
            "exists": False
        })

    coordinator = CenterCoordinatorProfile.objects.filter(user=user).first()

    assigned_centres = []

    if coordinator:
        assigned_centres = list(
            coordinator.centres.values_list("id", flat=True)
        )

    return JsonResponse({
        "exists": True,
        "centres": assigned_centres
    })
@csrf_exempt
def create_temp_user(request):

    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=400)

    email = request.session.get("cc_email")
    name = request.POST.get("name")
    password = request.POST.get("password")

    if not email:
        return JsonResponse({"error": "Email missing"}, status=400)

    if not name or not password:
        return JsonResponse({"error": "Missing fields"}, status=400)

    user = User.objects.create_user(
        username=email,
        email=email,
        password=password,
        full_name=name
    )

    request.session["cc_user_id"] = user.id

    return JsonResponse({"success": True})
def save_coordinator(request):

    email = request.session.get("cc_email")
    user_id = request.session.get("cc_user_id")

    centres = request.POST.getlist("centres")

    if user_id:
        user = User.objects.get(id=user_id)
    else:
        user = User.objects.get(email=email)

    profile, _ = CenterCoordinatorProfile.objects.get_or_create(user=user)
    profile.centres.set(centres)

    return redirect("create_center_coordinator")