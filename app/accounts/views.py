import random
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core.mail import send_mail
from django.shortcuts import render, redirect
from django.utils import timezone

from .models import User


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
    emaildefault = request.GET.get("email", "").strip().lower()
    display_name = emaildefault.split("@")[0]
    user_name = request.session.get("login_user_name") or display_name

    if login_method not in ["otp", "password"]:
        login_method = "otp"

    otp_blocked, otp_block_remaining = is_blocked(request, "otp_blocked_until")
    password_blocked, password_block_remaining = is_blocked(request, "password_blocked_until")

    if request.method == "POST":
        action = request.POST.get("action")
        email = request.POST.get("email") or request.session.get("login_otp_email", "")
        email = email.strip().lower()

        # === Druba Code for continuation ===
        if action == "switch_to_password":
            return render(request, "batches/student_email_otp.html", {
                "page_mode": "signin",
                "login_method": "password",
                "email": email,
                "user_name": user_name,
                "show_otp": False,
            })

        if action == "switch_to_otp":
            return render(request, "batches/student_email_otp.html", {
                "page_mode": "signin",
                "login_method": "otp",
                "email": email,
                "user_name": user_name,
                "show_otp": False,
            })
        # === Druba Code for email continuation End ===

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
                    "user_name": user_name,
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
                        "user_name": user_name,
                        "show_otp": False,
                        "error": "Maximum password attempts reached. Password login is blocked.",
                        "block_remaining_seconds": block_seconds,
                    })

                remaining_attempts = MAX_PASSWORD_ATTEMPTS - password_attempts

                return render(request, "batches/student_email_otp.html", {
                    "page_mode": "signin",
                    "login_method": "password",
                    "email": email,
                    "user_name": user_name,
                    "show_otp": False,
                    "error": f"Invalid email or password. Remaining attempts: {remaining_attempts}",
                })

            request.session.pop("password_attempts", None)
            request.session.pop("password_blocked_until", None)
            request.session.pop("password_block_count", None)

            login(request, user)
            return redirect("dashboard_redirect")
        
        # === Druba code for edit email otp START ===
        if action == "change_email":
            # --- Clear OTP session ---
            request.session.pop("login_otp", None)
            request.session.pop("login_otp_email", None)
            request.session.pop("login_otp_expires_at", None)
            request.session.pop("login_otp_attempts", None)
            request.session.pop("login_otp_send_count", None)

            # --- Clear user identity ---
            request.session.pop("login_user_name", None)

            # --- Clear password state ---
            request.session.pop("password_attempts", None)
            request.session.pop("password_blocked_until", None)
            request.session.pop("password_block_count", None)

            return render(request, "batches/student_email_otp.html", {
                "page_mode": "signin",
                "login_method": "otp",
                "show_otp": False,
                "email": request.POST.get("email", ""),
                "focus_email": True,
            })
        # === Druba code for edit email otp END ===

        if action == "send_login_otp":
            otp_blocked, otp_block_remaining = is_blocked(request, "otp_blocked_until")

            if otp_blocked:
                return render(request, "batches/student_email_otp.html", {
                    "page_mode": "signin",
                    "login_method": "otp",
                    "email": email,
                    "user_name": user_name,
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
                    "user_name": user_name,
                    "show_otp": True,
                    "error": "",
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
                    "user_name": user_name,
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
                    "user_name": user_name,
                    "show_otp": False,
                    "error": "Unauthorized Access!",
                })
            
            first_name = (user.full_name or "").strip().split(" ")[0]
            
            otp = str(random.randint(100000, 999999))
            expires_at = timezone.now() + timedelta(seconds=OTP_EXPIRY_SECONDS)

            request.session["login_otp_email"] = email
            request.session["login_otp"] = otp
            request.session["login_otp_expires_at"] = expires_at.isoformat()
            request.session["login_otp_attempts"] = 0
            request.session["login_otp_send_count"] = otp_send_count + 1
            request.session["login_user_name"] = first_name

            send_mail(
                subject="Your sign-in code | Amsys",
                message = (
                    f"{otp}\n\n"
                    "Use this code for verification.\n"
                    "Expires in 2 minutes.\n\n"
                    "Didn't request this? Ignore this email."
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )

            return render(request, "batches/student_email_otp.html", {
                "page_mode": "signin",
                "login_method": "otp",
                "email": email,
                "show_otp": True,
                "message": "OTP has been sent to your email.",
                "user_name": request.session.get("login_user_name"),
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
                    "user_name": user_name,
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
                    "user_name": user_name,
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
                    "user_name": user_name,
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
                    "user_name": user_name,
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
                    "user_name": user_name,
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
                    "user_name": user_name,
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
            "user_name": user_name,
            "show_otp": False,
            "error": "Invalid login request.",
        })
    

    return render(request, "batches/student_email_otp.html", {
        "page_mode": "signin",
        "login_method": login_method,
        "email": emaildefault,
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


def dashboard_redirect(request):
    if not request.user.is_authenticated:
        return redirect("signin")

    if request.user.role == "admin":
        return redirect("admin_dashboard")

    if request.user.role == "teacher":
        return redirect("teacher_dashboard")

    if request.user.role == "student":
        return redirect("student_dashboard")

    return redirect("signin")