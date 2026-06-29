<<<<<<< HEAD
import base64
from io import BytesIO
import io
import zipfile

import qrcode
from batches.models import Centre
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import check_password
from teachers.models import TeacherProfile
from batches.forms import TeacherBatchCreateForm
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from datetime import date
from django.utils.crypto import get_random_string
import time
from core.utils.email import send_html_email
import os
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.exceptions import ValidationError
from django.utils import timezone
from accounts.models import CenterCoordinatorProfile

from django.http import HttpResponse, HttpResponseForbidden

from django.template.loader import render_to_string


from batches.models import Batch, BatchStudent, BatchRegistrationLink
from batches.forms import BatchCreateForm,TeacherBatchCreateForm

from teachers.models import TeacherProfile
from teachers.forms import TeacherProfileUpdateForm

from students.models import StudentProfile

from courses.models import Course, CourseType
from courses.forms import CourseCreateForm

from class_sessions.models import ClassSession
from attendance.models import Attendance

from batches.forms import CentreForm
from django.db.models import Count, Q, Prefetch

from django.core.exceptions import ValidationError
from .forms import AttendanceSessionEditForm

from django.core.mail import EmailMultiAlternatives
from django.utils.html import strip_tags
from django.conf import settings

from django.core.paginator import Paginator
from django.http import JsonResponse

import json
from .models import PushSubscription
from django.views.decorators.http import require_POST
from django.contrib.staticfiles import finders
from students.utils import process_uploaded_photo
from django.utils.http import url_has_allowed_host_and_scheme
from django.contrib.auth import update_session_auth_hash

PW_OTP_VALID_SECONDS = 600   # 10 minutes
PW_OTP_RESEND_SECONDS = 60


def service_worker(request):
    path = finders.find("sw.js")
    if not path:
        raise Http404("sw.js not found")
    with open(path, encoding="utf-8") as f:
        return HttpResponse(f.read(), content_type="application/javascript")

        
def preview_otp_email(request):
    if not settings.DEBUG:
        from django.http import Http404
        raise Http404()

    context = {
        "otp": "000000",
        "email": "student@example.com",
        "valid_minutes": 0,
        "site_name": "AMS - NIELIT Agartala",
        "site": "https://ams.nielitagt.in",
    }
    return render(request, "emails/otp_registration.html", context)

def index(request):
    context = {"enable_output_css": True}
    context.update(get_public_batches(request))
    return render(request, "core/index.html", context)

@login_required
def create_course_type(request):
    if request.user.role != "admin":
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        is_active = request.POST.get("is_active") == "on"

        if not name:
            messages.error(
                request,
                "Course type name is required."
            )

        elif CourseType.objects.filter(name__iexact=name).exists():
            messages.error(
                request,
                "Course type already exists."
            )

        else:
            CourseType.objects.create(
                name=name,
                is_active=is_active
            )

            messages.success(
                request,
                "Course type created successfully."
            )

            return redirect("create_course_type")

    course_types = CourseType.objects.all().order_by("-id")

    context = {
        "course_types": course_types,
    }

    return render(
        request,
        "core/create_course_type.html",
        context
    )

@login_required
def create_course(request):
    if request.user.role != "admin":
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    course_form = CourseCreateForm()

    if request.method == "POST":
        course_form = CourseCreateForm(request.POST)

        if course_form.is_valid():
            course_form.save()

            messages.success(
                request,
                "Course created successfully."
            )
            return redirect("create_course")

        else:
            messages.error(
                request,
                "Please correct the course form errors."
            )

    # ADD THIS
    courses = Course.objects.select_related(
        "course_type"
    ).order_by("-created_at")

    context = {
        "course_form": course_form,
        "courses": courses,  # ADD THIS
    }

    return render(
        request,
        "core/create_course.html",
        context
    )
def toggle_course_status(request, course_id):
    if request.user.role != "admin":
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    course = get_object_or_404(Course, id=course_id)

    course.is_active = not course.is_active
    course.save()

    messages.success(
        request,
        f"{course.name} status updated successfully."
    )

    return redirect("create_course")
@login_required
def create_batch(request):

    # ---------- FORM SELECTION ----------
    if request.user.role == "admin":
        batch_form = BatchCreateForm(user=request.user)

    elif request.user.role == "teacher":
        batch_form = TeacherBatchCreateForm(user=request.user)

    elif request.user.role == "center_coordinator":
        batch_form = BatchCreateForm(user=request.user)

    else:

        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    # ---------- POST ----------
    if request.method == "POST":

        # ADMIN
        if request.user.role == "admin":

            batch_form = BatchCreateForm(request.POST, user=request.user)

            if batch_form.is_valid():

                batch = batch_form.save(commit=False)

                if not batch.assigned_teacher:

                    messages.error(
                        request,
                        "Please assign a teacher."
                    )

                    return redirect("create_batch")

                if batch.assigned_teacher.user.role != "teacher":

                    messages.error(
                        request,
                        "Invalid teacher selected."
                    )

                    return redirect("create_batch")

                batch.is_approved = True

                batch.save()

                messages.success(
                    request,
                    "Batch created successfully."
                )

                return redirect("admin_dashboard")

            else:

                messages.error(
                    request,
                    "Please correct the batch form errors."
                )


        # TEACHER
        elif request.user.role == "teacher":

            teacher = get_object_or_404(
                TeacherProfile,
                user=request.user
            )

            batch_form = TeacherBatchCreateForm(request.POST, user=request.user)

            if batch_form.is_valid():

                batch = batch_form.save(commit=False)

                batch.assigned_teacher = teacher

                batch.is_approved = False

                batch.save()

                messages.success(
                    request,
                    "Batch request submitted for admin approval."
                )

                return redirect("teacher_dashboard")

            else:

                messages.error(
                    request,
                    "Please correct the batch form errors."
                )
        elif request.user.role == "center_coordinator":

            batch_form = BatchCreateForm(request.POST, user=request.user)

            if batch_form.is_valid():
            
                batch = batch_form.save(commit=False)

                coordinator = CenterCoordinatorProfile.objects.filter(
                    user=request.user
                ).prefetch_related("centres").first()

                # IMPORTANT: assign centre (this is usually missing)
                batch.centre = coordinator.centres.first()

                batch.is_approved = True

                batch.save()

                messages.success(
                    request,
                    "Batch created successfully."
                )

                return redirect("coordinator_dashboard")

            else:
                messages.error(
                    request,
                    "Please correct the batch form errors."
                )


    # ---------- FALLBACK ----------
    context = {
        "batch_form": batch_form,
    }

    return render(request, "core/create_batch.html", {
    "batch_form": batch_form
    })

def can_manage_batch(user, batch):

    if not user.is_authenticated:
        return False

    # ADMIN: full access
    if user.role == "admin":
        return True

    # TEACHER: only assigned batch
    if (
        user.role == "teacher"
        and batch.assigned_teacher
        and batch.assigned_teacher.user == user
    ):
        return True

    # CENTER COORDINATOR: only batches of assigned centres
    if user.role == "center_coordinator":

        coordinator = CenterCoordinatorProfile.objects.filter(
            user=user
        ).prefetch_related("centres").first()

        if not coordinator:
            return False

        return coordinator.centres.filter(
            id=batch.centre_id
        ).exists()

    return False

def create_default_absent_attendance_for_session(session):
    approved_students = BatchStudent.objects.filter(
        batch=session.batch,
        is_approved=True
    ).select_related("student")

    for batch_student in approved_students:
        Attendance.objects.get_or_create(
            session=session,
            student=batch_student.student,
            defaults={"status": "absent"}
        )


def mark_previous_sessions_absent(batch_student):
    join_date = timezone.now().date()

    previous_sessions = ClassSession.objects.filter(
    batch=batch_student.batch,
    session_date__lt=join_date  # Corrected from 'date' to 'session_date'
    )
    for session in previous_sessions:
        Attendance.objects.get_or_create(
            session=session,
            student=batch_student.student,
            defaults={"status": "absent"}
        )

def attach_batch_link_and_qr(request, batches):
    for batch in batches:
        batch.registration_url = None
        batch.qr_code = None

        active_link = BatchRegistrationLink.objects.filter(
            batch=batch,
            is_active=True
        ).first()

        batch.active_link = active_link

        if active_link:
            registration_url = request.build_absolute_uri(
                reverse("student_email_otp_entry", args=[active_link.token])
            )
            if not settings.DEBUG:
                registration_url = registration_url.replace("http://", "https://")

            qr = qrcode.make(registration_url)
            buffer = BytesIO()
            qr.save(buffer, format="PNG")

            batch.registration_url = registration_url
            batch.qr_code = base64.b64encode(buffer.getvalue()).decode("utf-8")

    return batches

@login_required
def admin_dashboard(request):

    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    batches = Batch.objects.filter(
        is_approved=True,
        ended_at__isnull=True
    ).select_related(
        "course",
        "course__course_type",
        "assigned_teacher",
        "assigned_teacher__user",
    ).annotate(
        student_count=Count(
            "batch_students",
            filter=Q(batch_students__is_approved=True)
        )
    ).order_by("-created_at")[:5]


    for batch in batches:

        batch.registration_url = None

        batch.qr_code = None

        active_link = BatchRegistrationLink.objects.filter(
            batch=batch,
            is_active=True
        ).first()

        batch.active_link = active_link

        if active_link:

            registration_url = request.build_absolute_uri(
                reverse(
                    "student_email_otp_entry",
                    args=[active_link.token]
                )
            )
            if not settings.DEBUG:
                registration_url = registration_url.replace("http://", "https://")

            qr = qrcode.make(registration_url)

            buffer = BytesIO()

            qr.save(buffer, format="PNG")

            batch.registration_url = registration_url

            batch.qr_code = base64.b64encode(
                buffer.getvalue()
            ).decode("utf-8")

    teachers = TeacherProfile.objects.select_related(
        "user"
    ).prefetch_related(
        Prefetch(
            "batches",
            queryset=Batch.objects.filter(ended_at__isnull=True).select_related(
                "course", "course__course_type"
            ),
            to_attr="active_batches",
        ),
    ).order_by("-id")[:3]

    summary = {

        "total_courses": Course.objects.count(),

        "total_batches": Batch.objects.filter(
            ended_at__isnull=True
        ).count(),

        "total_archived_batches": Batch.objects.filter(
            ended_at__isnull=False
        ).count(),

        "total_pending_batches": Batch.objects.filter(
            is_approved=False
        ).count(),

        "total_pending_students": BatchStudent.objects.filter(
            is_approved=False
        ).count(),

        "total_teachers": TeacherProfile.objects.count(),

        #"total_students": StudentProfile.objects.count(),
        "total_students": BatchStudent.objects.filter(
            is_approved=True
        ).count(),
    }
    has_student_profile = StudentProfile.objects.filter(
        user=request.user
    ).exists()

    context = {

        "summary": summary,

        "batches": batches,

        "teachers": teachers,

        "has_student_profile": has_student_profile,
    }

    return render(
        request,
        "core/admin_dashboard.html",
        context
    )

@login_required
def coordinator_dashboard(request):

    if request.user.role != "center_coordinator":
        return render(request, "core/unauthorized.html", status=403)

    coordinator = CenterCoordinatorProfile.objects.filter(
        user=request.user
    ).select_related(
        "user"
    ).prefetch_related(
        "centres"
    ).first()

    if not coordinator:
        return render(request, "core/unauthorized.html", status=403)

    assigned_centres = coordinator.centres.all()

    # -------------------------------------------------
    # BASE QUERY
    # -------------------------------------------------
    batches_qs = Batch.objects.filter(
        centre__in=assigned_centres
    ).select_related(
        "course",
        "course__course_type",
        "assigned_teacher",
        "assigned_teacher__user",
    )

    # -------------------------------------------------
    # CENTRE WISE DATA
    # -------------------------------------------------
    centre_data = []

    for centre in assigned_centres:

        centre_batches = batches_qs.filter(centre=centre)

        total_batches = centre_batches.count()

        active_batches = centre_batches.filter(
            is_approved=True,
            ended_at__isnull=True
        ).count()

        pending_batches = centre_batches.filter(
            is_approved=False
        ).count()

        total_students = BatchStudent.objects.filter(
            batch__centre=centre,
            is_approved=True
        ).count()

        pending_students = BatchStudent.objects.filter(
            batch__centre=centre,
            is_approved=False
        ).count()

        course_stats = centre_batches.values(
            "course__id",
            "course__name",
            "course__course_type__name"
        ).annotate(
            batch_count=Count("id"),
            active_batch_count=Count(
                "id",
                filter=Q(is_approved=True, ended_at__isnull=True)
            ),
            pending_batch_count=Count(
                "id",
                filter=Q(is_approved=False)
            ),
            student_count=Count(
                "batch_students",
                filter=Q(batch_students__is_approved=True)
            ),
            pending_student_count=Count(
                "batch_students",
                filter=Q(batch_students__is_approved=False)
            ),
        ).order_by("course__name")

        centre_data.append({
            "centre": centre,
            "total_batches": total_batches,
            "active_batches": active_batches,
            "total_pending_batches": pending_batches,
            "total_students": total_students,
            "total_pending_students": pending_students,
            "course_stats": course_stats,
        })

    # -------------------------------------------------
    # TOP 5 BATCHES
    # -------------------------------------------------
    batches = Batch.objects.filter(
        centre__in=assigned_centres,
        is_approved=True,
        ended_at__isnull=True
    ).select_related(
        "course",
        "course__course_type",
        "assigned_teacher",
        "assigned_teacher__user",
    ).annotate(
        student_count=Count(
            "batch_students",
            filter=Q(batch_students__is_approved=True)
        )
    ).order_by("-created_at")[:5]

    # -------------------------------------------------
    # QR + REGISTRATION LINK
    # -------------------------------------------------
    for batch in batches:

        batch.registration_url = None
        batch.qr_code = None

        active_link = BatchRegistrationLink.objects.filter(
            batch=batch,
            is_active=True
        ).first()

        batch.active_link = active_link

        if active_link:

            registration_url = request.build_absolute_uri(
                reverse(
                    "student_email_otp_entry",
                    args=[active_link.token]
                )
            )

            if not settings.DEBUG:
                registration_url = registration_url.replace("http://", "https://")

            qr = qrcode.make(registration_url)
            buffer = BytesIO()
            qr.save(buffer, format="PNG")

            batch.registration_url = registration_url
            batch.qr_code = base64.b64encode(
                buffer.getvalue()
            ).decode("utf-8")

    # -------------------------------------------------
    # SUMMARY
    # -------------------------------------------------
    summary = {
        "total_courses": Course.objects.count(),
        "total_centres": assigned_centres.count(),
        "total_batches": batches_qs.filter(ended_at__isnull=True).count(),
        "total_archived_batches": batches_qs.filter(ended_at__isnull=False).count(),
        "total_pending_batches": batches_qs.filter(is_approved=False).count(),
        "total_pending_students": BatchStudent.objects.filter(
            batch__centre__in=assigned_centres,
            is_approved=False
        ).count(),
        "total_teachers": TeacherProfile.objects.filter(
            batches__centre__in=assigned_centres
        ).distinct().count(),
        "total_students": BatchStudent.objects.filter(
            batch__centre__in=assigned_centres,
            is_approved=True
        ).count(),
    }
    teachers = TeacherProfile.objects.select_related(
        "user"
    ).prefetch_related(
        Prefetch(
            "batches",
            queryset=Batch.objects.filter(ended_at__isnull=True).select_related(
                "course", "course__course_type"
            ),
            to_attr="active_batches",
        ),
    ).order_by("-id")[:3]


    return render(
        request,
        "core/admin_dashboard.html",
        {
            "summary": summary,
            "centre_data": centre_data,
            "batches": batches,
            "teachers": teachers,
            "is_coordinator": True,
        }
    )
@login_required
def admin_batch_approvals(request):
    if request.user.role == ["admin","center_coordinator"]:
        return render(request, "core/unauthorized.html", status=403)

    pending_batches = Batch.objects.filter(is_approved=False).select_related(
        "course",
        "course__course_type",
        "assigned_teacher",
        "assigned_teacher__user",
    )

    return render(
        request,
        "core/admin_batch_approvals.html",
        {
            "pending_batches": pending_batches,
            "has_student_profile": StudentProfile.objects.filter(user=request.user).exists(),
        }
    )
@login_required
def admin_approved_batches(request):

    if request.user.role not in ["admin", "center_coordinator", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    centres = Centre.objects.all().order_by("centre_name")

    batches_qs = Batch.objects.filter(
        is_approved=True,
        ended_at__isnull=True
    ).select_related(
        "centre",
        "course",
        "course__course_type",
        "assigned_teacher",
        "assigned_teacher__user",
    ).prefetch_related(
        "registration_links"
    ).annotate(
        student_count=Count(
            "batch_students",
            filter=Q(batch_students__is_approved=True)
        )
    ).order_by("-created_at")

    # -----------------------------
    # ROLE FILTERING
    # -----------------------------
    if request.user.role == "teacher":

        teacher = get_object_or_404(
            TeacherProfile,
            user=request.user
        )

        batches_qs = batches_qs.filter(
            assigned_teacher=teacher
        )

    elif request.user.role == "center_coordinator":

        coordinator = get_object_or_404(
            CenterCoordinatorProfile.objects.prefetch_related(
                "centres"
            ),
            user=request.user
        )

        batches_qs = batches_qs.filter(
            centre__in=coordinator.centres.all()
        )

        centres = coordinator.centres.all().order_by(
            "centre_name"
        )

    search = request.GET.get("search")
    centre_id = request.GET.get("center")
    from_date = request.GET.get("from_date")
    to_date = request.GET.get("to_date")

    if search:
        batches_qs = batches_qs.filter(
            name__icontains=search
        )

    if centre_id:
        batches_qs = batches_qs.filter(
            centre_id=centre_id
        )

    if from_date:
        batches_qs = batches_qs.filter(
            created_at__date__gte=from_date
        )

    if to_date:
        batches_qs = batches_qs.filter(
            created_at__date__lte=to_date
        )

    paginator = Paginator(batches_qs, 10)

    page_obj = paginator.get_page(
        request.GET.get("page", 1)
    )

    batches_page = list(page_obj.object_list)

    for batch in batches_page:

        batch.registration_url = None
        batch.qr_code = None

        batch.whatsapp_qr = None

        if batch.whatsapp_link:

            whatsapp_qr = qrcode.make(
                batch.whatsapp_link
            )

            whatsapp_buffer = BytesIO()

            whatsapp_qr.save(
                whatsapp_buffer,
                format="PNG"
            )

            batch.whatsapp_qr = base64.b64encode(
                whatsapp_buffer.getvalue()
            ).decode("utf-8")

        active_link = BatchRegistrationLink.objects.filter(
            batch=batch,
            is_active=True
        ).first()

        batch.active_link = active_link

        if active_link:

            registration_url = request.build_absolute_uri(
                reverse(
                    "student_email_otp_entry",
                    args=[active_link.token]
                )
            )

            if not settings.DEBUG:
                registration_url = registration_url.replace(
                    "http://",
                    "https://"
                )

            qr = qrcode.make(
                registration_url
            )

            buffer = BytesIO()

            qr.save(
                buffer,
                format="PNG"
            )

            batch.registration_url = registration_url

            batch.qr_code = base64.b64encode(
                buffer.getvalue()
            ).decode("utf-8")

    is_ajax = (
        request.headers.get(
            "X-Requested-With"
        ) == "XMLHttpRequest"
    )

    if is_ajax:

        html = render_to_string(
            "core/partials/_batch_cards.html",
            {
                "batches": batches_page
            },
            request=request,
        )

        return JsonResponse({
            "html": html,
            "has_next": page_obj.has_next(),
            "next_page": (
                page_obj.next_page_number()
                if page_obj.has_next()
                else None
            ),
            "total_count": paginator.count,
        })

    return render(
        request,
        "core/admin_approved_batches.html",
        {
            "batches": batches_page,
            "centres": centres,
            "has_next": page_obj.has_next(),
            "next_page": (
                page_obj.next_page_number()
                if page_obj.has_next()
                else None
            ),
            "total_count": paginator.count,
            "has_student_profile": StudentProfile.objects.filter(
                user=request.user
            ).exists(),
        }
    )
@login_required
def admin_batches_print(request):

    if request.user.role not in ["admin","center_coordinator","teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    batches_qs = Batch.objects.filter(
        is_approved=True,
        ended_at__isnull=True
    ).select_related(
        "centre",
        "course",
        "course__course_type",
        "assigned_teacher",
        "assigned_teacher__user",
    ).annotate(
        student_count=Count(
            "batch_students",
            filter=Q(batch_students__is_approved=True)
        )
    ).order_by("-created_at")

    if request.user.role == "teacher":
        teacher = get_object_or_404(TeacherProfile, user=request.user)
        batches_qs = batches_qs.filter(assigned_teacher=teacher)

    # Carry over the same filters from the main page
    search = request.GET.get("search")
    centre_id = request.GET.get("center")
    from_date = request.GET.get("from_date")
    to_date = request.GET.get("to_date")

    if search:
        batches_qs = batches_qs.filter(name__icontains=search)
    if centre_id:
        batches_qs = batches_qs.filter(centre_id=centre_id)
    if from_date:
        batches_qs = batches_qs.filter(created_at__date__gte=from_date)
    if to_date:
        batches_qs = batches_qs.filter(created_at__date__lte=to_date)

    return render(
        request,
        "core/admin_batches_print.html",
        {
            "batches": batches_qs,
            "total_count": batches_qs.count(),
        }
    )

def unauthorized(request):
    return render(request, "core/unauthorized.html", status=403)

@login_required
def admin_student_approvals(request):

    # =========================
    # ALLOW ONLY ADMIN + TEACHER + COORDINATOR
    # =========================
    if request.user.role not in ["admin", "center_coordinator", "teacher"]:
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    search = request.GET.get("search", "").strip()

    selected_batch_id = request.GET.get("batch", "").strip()

    # =========================
    # ADMIN
    # =========================
    if request.user.role == "admin":

        approved_batches = Batch.objects.filter(
            is_approved=True
        ).select_related(
            "course",
            "course__course_type",
            "assigned_teacher__user"
        )

        pending_students = BatchStudent.objects.filter(
            is_approved=False,
            batch__is_approved=True
        ).select_related(
            "student__user",
            "batch",
            "batch__course",
            "batch__course__course_type",
            "batch__assigned_teacher__user"
        )

        all_students = StudentProfile.objects.select_related(
            "user"
        ).all()

    # =========================
    # TEACHER
    # =========================
    elif request.user.role == "teacher":

        teacher = get_object_or_404(
            TeacherProfile,
            user=request.user
        )

        approved_batches = Batch.objects.filter(
            is_approved=True,
            assigned_teacher=teacher
        ).select_related(
            "course",
            "course__course_type",
            "assigned_teacher__user"
        )

        pending_students = BatchStudent.objects.filter(
            is_approved=False,
            batch__is_approved=True,
            batch__assigned_teacher=teacher
        ).select_related(
            "student__user",
            "batch",
            "batch__course",
            "batch__course__course_type",
            "batch__assigned_teacher__user"
        )

        all_students = StudentProfile.objects.filter(
            batch_students__batch__assigned_teacher=teacher
        ).select_related(
            "user"
        ).distinct()

    # =========================
    # CENTER COORDINATOR
    # =========================
    else:
    
        coordinator = get_object_or_404(
            CenterCoordinatorProfile,
            user=request.user
        )
    
        assigned_centres = coordinator.centres.all()
    
        approved_batches = Batch.objects.filter(
            is_approved=True,
            centre__in=assigned_centres
        ).select_related(
            "course",
            "course__course_type",
            "assigned_teacher__user"
        )
    
        pending_students = BatchStudent.objects.filter(
            is_approved=False,
            batch__is_approved=True,
            batch__centre__in=assigned_centres
        ).select_related(
            "student__user",
            "batch",
            "batch__course",
            "batch__course__course_type",
            "batch__assigned_teacher__user"
        )

        print("Coordinator:", coordinator.user.full_name)

        print("Assigned Centres:", list(
            assigned_centres.values("id", "centre_name")
        ))

        print("Approved Batches:", list(
            approved_batches.values(
                "id",
                "name",
                "centre__centre_name"
            )
        ))

        print("Pending Students:", list(
            pending_students.values(
                "id",
                "student__user__full_name",
                "batch__name",
                "batch__centre__centre_name",
                "is_approved"
            )
        ))

        all_students = StudentProfile.objects.filter(
            batch_students__batch__centre__in=assigned_centres
        ).select_related(
            "user"
        ).distinct()
    # =========================
    # SEARCH FILTER
    # =========================
    if search:

        pending_students = pending_students.filter(
            Q(student__user__full_name__icontains=search) |
            Q(student__user__email__icontains=search) |
            Q(student__phone_number__icontains=search) |
            Q(batch__name__icontains=search) |
            Q(batch__course__name__icontains=search)
        )

        all_students = all_students.filter(
            Q(user__full_name__icontains=search) |
            Q(user__email__icontains=search) |
            Q(phone_number__icontains=search)
        ).distinct()

    # =========================
    # BATCH FILTER
    # =========================
    if selected_batch_id:

        pending_students = pending_students.filter(
            batch_id=selected_batch_id
        )

        all_students = all_students.filter(
            batch_students__batch_id=selected_batch_id
        ).distinct()

    # =========================
    # STUDENT BATCH MAP
    # =========================
    student_batch_rows = BatchStudent.objects.filter(
        batch__is_approved=True
    ).select_related(
        "batch",
        "batch__course",
        "batch__course__course_type",
        "student"
    )
    
    # =========================
    # ROLE SECURITY
    # =========================
    if request.user.role == "teacher":
    
        teacher = get_object_or_404(
            TeacherProfile,
            user=request.user
        )
    
        student_batch_rows = student_batch_rows.filter(
            batch__assigned_teacher=teacher
        )
    
    elif request.user.role == "center_coordinator":
    
        coordinator = get_object_or_404(
            CenterCoordinatorProfile,
            user=request.user
        )
    
        assigned_centres = coordinator.centres.all()
    
        student_batch_rows = student_batch_rows.filter(
            batch__centre__in=assigned_centres
        )
     # =========================
    # CREATE STUDENT BATCH MAP
    # =========================
    student_batch_map = {}
    
    for row in student_batch_rows:
        student_batch_map.setdefault(
            row.student_id,
            []
        ).append(row)
    
    all_students = all_students.order_by("-id")
    
    # =========================
    # PAGINATION
    # =========================
    page = request.GET.get("page", 1)

    paginator = Paginator(all_students, 20)

    all_students = paginator.get_page(page)

    if request.headers.get("x-requested-with") == "XMLHttpRequest":

        html = render_to_string(
            "core/partials/student_rows.html",
            {
                "all_students": all_students,
                "student_batch_map": student_batch_map,
                "request": request
            }
        )

        return JsonResponse({
            "html": html,
            "has_next": all_students.has_next()
        })

    return render(
        request,
        "core/admin_student_approvals.html",
        {
            "pending_students": pending_students,
            "all_students": all_students,
            "approved_batches": approved_batches,
            "student_batch_map": student_batch_map,
            "search": search,
            "selected_batch_id": selected_batch_id,
            "has_student_profile": StudentProfile.objects.filter(
                user=request.user
            ).exists(),
        }
    ) 
@login_required
def centre_management(request):

    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    if request.method == "POST":

        form = CentreForm(request.POST)

        if form.is_valid():
            form.save()

            messages.success(request, "Centre created successfully.")
            return redirect("centre_management")

        messages.error(request, "Please correct the errors below.")

    else:
        form = CentreForm()

    centres = Centre.objects.all().order_by("-created_at")

    return render(
        request,
        "core/centre_management.html",
        {
            "form": form,
            "centres": centres,
        }
    )
@login_required
def toggle_centre_status(request, centre_id):

    if request.user.role != "admin":
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    centre = get_object_or_404(
        Centre,
        id=centre_id
    )

    centre.is_active = not centre.is_active
    centre.save()

    messages.success(
        request,
        f"{centre.centre_name} status updated successfully."
    )

    return redirect("centre_management")
@login_required
def archive_batch(request, batch_id):
    if request.user.role not in ["admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    if request.user.role == "admin":
        batch = get_object_or_404(
            Batch,
            id=batch_id,
            is_approved=True
        )

    else:
        teacher = get_object_or_404(TeacherProfile, user=request.user)

        batch = get_object_or_404(
            Batch,
            id=batch_id,
            assigned_teacher=teacher,
            is_approved=True
        )

    if request.method == "POST":
        batch.is_closed = True
        batch.ended_at = timezone.now()
        batch.save()

        messages.success(request, "Batch archived successfully.")
        return redirect("admin_approved_batches")

    return redirect("admin_approved_batches")

@login_required
def archived_batches(request):

    if request.user.role not in ["admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    batches_qs = Batch.objects.filter(
        is_approved=True,
        ended_at__isnull=False
    ).select_related(
        "course",
        "course__course_type",
        "assigned_teacher",
        "assigned_teacher__user",
    )

    if request.user.role == "teacher":
        teacher = get_object_or_404(TeacherProfile, user=request.user)
        batches_qs = batches_qs.filter(assigned_teacher=teacher)

    batches_qs = batches_qs.order_by("-ended_at")

    paginator = Paginator(batches_qs, 10)
    page_obj = paginator.get_page(request.GET.get("page", 1))

    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if is_ajax:
        html = render_to_string(
            "core/partials/_archived_batch_cards.html",
            {"batches": page_obj.object_list},
            request=request,
        )
        return JsonResponse({
            "html": html,
            "has_next": page_obj.has_next(),
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
            "total_count": paginator.count,
        })

    return render(request, "core/archived_batches.html", {
        "batches": page_obj.object_list,
        "has_next": page_obj.has_next(),
        "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
        "total_count": paginator.count,
        "has_student_profile": StudentProfile.objects.filter(user=request.user).exists(),
    })

@login_required
def admin_link_student_batch(request, student_id):
    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    student = get_object_or_404(StudentProfile, id=student_id)

    if request.method == "POST":
        batch_id = request.POST.get("batch_id")

        batch = get_object_or_404(
            Batch,
            id=batch_id,
            is_approved=True
        )

        batch_student, created = BatchStudent.objects.get_or_create(
            student=student,
            batch=batch,
            defaults={
                "is_approved": True
            }
        )

        if not created:
            batch_student.is_approved = True
            batch_student.save()
            messages.info(request, "Student is already linked with this batch.")
        else:
            messages.success(request, "Student linked with batch successfully.")

    return redirect("admin_student_approvals")
@login_required
def approve_batch(request, batch_id):

    batch = get_object_or_404(Batch, id=batch_id)

    # ADMIN: full access
    if request.user.role == "admin":
        batch.is_approved = True
        batch.save()

        messages.success(request, "Batch approved successfully.")
        return redirect("admin_dashboard")

    # CENTER COORDINATOR: limited to assigned centres
    elif request.user.role == "center_coordinator":

        coordinator = get_object_or_404(
            CenterCoordinatorProfile,
            user=request.user
        )

        # check centre ownership
        if not coordinator.centres.filter(id=batch.centre_id).exists():
            return render(
                request,
                "core/unauthorized.html",
                status=403
            )

        batch.is_approved = True
        batch.save()

        messages.success(request, "Batch approved successfully.")
        return redirect("coordinator_dashboard")

    # OTHERS: blocked
    return render(request, "core/unauthorized.html", status=403)

@login_required
def reject_batch(request, batch_id):

    batch = get_object_or_404(Batch, id=batch_id)

    # ADMIN: full access
    if request.user.role == "admin":
        batch.delete()

        messages.success(request, "Batch request rejected successfully.")
        return redirect("admin_dashboard")

    # CENTER COORDINATOR: only their assigned centres
    elif request.user.role == "center_coordinator":

        coordinator = get_object_or_404(
            CenterCoordinatorProfile,
            user=request.user
        )

        if not coordinator.centres.filter(id=batch.centre_id).exists():
            return render(
                request,
                "core/unauthorized.html",
                status=403
            )

        batch.delete()

        messages.success(request, "Batch request rejected successfully.")
        return redirect("coordinator_dashboard")

    # OTHERS blocked
    return render(request, "core/unauthorized.html", status=403)
@login_required
def approve_student_registration(request, batch_student_id):

    if request.user.role not in ["admin", "teacher", "center_coordinator"]:
        return render(request, "core/unauthorized.html", status=403)

    if request.user.role == "admin":
        batch_student = get_object_or_404(
            BatchStudent,
            id=batch_student_id,
            is_approved=False,
            batch__is_approved=True,
        )
        default = "admin_dashboard"

    elif request.user.role == "teacher":
        teacher = get_object_or_404(TeacherProfile, user=request.user)

        batch_student = get_object_or_404(
            BatchStudent,
            id=batch_student_id,
            batch__assigned_teacher=teacher,
            batch__is_approved=True,
            is_approved=False,
        )
        default = "teacher_dashboard"

    else:
        coordinator = get_object_or_404(
            CenterCoordinatorProfile,
            user=request.user
        )

        batch_student = get_object_or_404(
            BatchStudent,
            id=batch_student_id,
            batch__centre__in=coordinator.centres.all(),
            batch__is_approved=True,
            is_approved=False,
        )
        default = "coordinator_dashboard"

    batch_student.is_approved = True
    batch_student.save()
    mark_previous_sessions_absent(batch_student)

    messages.success(request, "Student registration approved successfully.")

    return _redirect_after_action(request, default)
@login_required
def reject_student_registration(request, batch_student_id):

    if request.user.role not in ["admin", "teacher", "center_coordinator"]:
        return render(request, "core/unauthorized.html", status=403)

    if request.user.role == "admin":
        batch_student = get_object_or_404(
            BatchStudent,
            id=batch_student_id,
            is_approved=False,
            batch__is_approved=True,
        )
        default = "admin_dashboard"

    elif request.user.role == "teacher":
        teacher = get_object_or_404(TeacherProfile, user=request.user)

        batch_student = get_object_or_404(
            BatchStudent,
            id=batch_student_id,
            batch__assigned_teacher=teacher,
            batch__is_approved=True,
            is_approved=False,
        )
        default = "teacher_dashboard"

    else:
        coordinator = get_object_or_404(
            CenterCoordinatorProfile,
            user=request.user
        )

        batch_student = get_object_or_404(
            BatchStudent,
            id=batch_student_id,
            batch__centre__in=coordinator.centres.all(),
            batch__is_approved=True,
            is_approved=False,
        )
        default = "coordinator_dashboard"

    batch_student.delete()

    messages.success(request, "Student registration rejected successfully.")

    return _redirect_after_action(request, default)
@login_required
def teacher_dashboard(request):

    if request.user.role != "teacher":
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    teacher = get_object_or_404(
        TeacherProfile,
        user=request.user
    )

    # APPROVED BATCHES
    approved_batches_qs = Batch.objects.filter(
        assigned_teacher=teacher,
        is_approved=True,
        ended_at__isnull=True
    ).select_related(
        "course",
        "course__course_type",
        "assigned_teacher",
        "assigned_teacher__user"
    ).prefetch_related(
        "registration_links"
    ).annotate(
        student_count=Count(
            "batch_students",
            filter=Q(batch_students__is_approved=True)
        )
    ).order_by(
        "-created_at"
    )

    approved_batches_count = approved_batches_qs.count()

    batches = list(approved_batches_qs[:5])

    has_active_links = any(
        batch.registration_links.filter(
            is_active=True
        ).exists()
        for batch in batches
    )

    attach_batch_link_and_qr(
        request,
        batches
    )

    # PENDING BATCHES
    pending_batches = Batch.objects.filter(
        assigned_teacher=teacher,
        is_approved=False
    ).select_related(
        "course",
        "course__course_type",
        "assigned_teacher",
        "assigned_teacher__user"
    ).order_by(
        "-created_at"
    )

    # PENDING STUDENTS
    pending_students = BatchStudent.objects.filter(
        batch__assigned_teacher=teacher,
        batch__is_approved=True,
        is_approved=False
    ).select_related(
        "student",
        "student__user",
        "batch",
        "batch__course",
        "batch__course__course_type"
    ).order_by(
        "-created_at"
    )

    # STUDENT VIEW
    has_student_profile = StudentProfile.objects.filter(
        user=request.user
    ).exists()

    return render(request, "core/teacher_dashboard.html", {

        "teacher": teacher,

        "batches": batches,

        "approved_batches_count": approved_batches_count,

        "pending_batches": pending_batches,

        "pending_students": pending_students,

        "has_student_profile": has_student_profile,

        "has_active_links": has_active_links,

        "vapid_public_key": settings.VAPID_PUBLIC_KEY,

    })

@login_required
def teacher_update_profile(request):
    if request.user.role != "teacher":
        return render(request, "core/unauthorized.html", status=403)

    teacher = get_object_or_404(TeacherProfile, user=request.user)

    if request.method == "POST":
        form = TeacherProfileUpdateForm(request.POST, instance=teacher)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile has been updated.")
            return redirect("teacher_update_profile")
        messages.error(request, "Please correct the errors below.")
    else:
        form = TeacherProfileUpdateForm(instance=teacher)
    
    resend_wait = 0
    sent_at = request.session.get("pw_otp_sent_at")
    if sent_at:
        resend_wait = max(0, int(PW_OTP_RESEND_SECONDS - (time.time() - sent_at)))

    return render(request, "teachers/update_profile.html", {
        "form": form,
        "otp_pending": bool(request.session.get("pw_otp")),
        "otp_just_sent": request.session.pop("pw_otp_just_sent", False),
        "resend_wait": resend_wait,
    })


@login_required
def teacher_send_password_otp(request):
    if request.user.role != "teacher":
        return render(request, "core/unauthorized.html", status=403)
    if request.method != "POST":
        return redirect("teacher_update_profile")

    last = request.session.get("pw_otp_sent_at")
    if last and (time.time() - last) < PW_OTP_RESEND_SECONDS:
        messages.error(request, "Please wait a moment before requesting another code.")
        return redirect("teacher_update_profile")

    otp = get_random_string(6, "0123456789")
    request.session["pw_otp"] = otp
    request.session["pw_otp_sent_at"] = time.time()

    try:
        send_html_email(
            subject="Password Change Verification Code",
            template="emails/otp_login.html",
            context={"otp": otp, "valid_minutes": PW_OTP_VALID_SECONDS // 60},
            recipient=request.user.email,
            fail_silently=False,
        )
        request.session["pw_otp_just_sent"] = True
        messages.success(request, "We've emailed a verification code to your address.")
    except Exception:
        request.session.pop("pw_otp", None)
        request.session.pop("pw_otp_sent_at", None)
        messages.error(request, "Couldn't send the code. Please try again.")

    return redirect("teacher_update_profile")


@login_required
def teacher_change_password(request):
    if request.user.role != "teacher":
        return render(request, "core/unauthorized.html", status=403)
    if request.method != "POST":
        return redirect("teacher_update_profile")

    otp_input        = request.POST.get("otp", "").strip()
    new_password     = request.POST.get("new_password", "")
    confirm_password = request.POST.get("confirm_password", "")

    saved_otp = request.session.get("pw_otp")
    sent_at   = request.session.get("pw_otp_sent_at")

    if not saved_otp or not sent_at:
        messages.error(request, "Please request a verification code first.")
        return redirect("teacher_update_profile")

    if time.time() - sent_at > PW_OTP_VALID_SECONDS:
        request.session.pop("pw_otp", None)
        request.session.pop("pw_otp_sent_at", None)
        messages.error(request, "The verification code expired. Please request a new one.")
        return redirect("teacher_update_profile")

    if otp_input != saved_otp:
        messages.error(request, "Invalid verification code.")
        return redirect("teacher_update_profile")

    if not new_password or not confirm_password:
        messages.error(request, "Both password fields are required.")
        return redirect("teacher_update_profile")

    if new_password != confirm_password:
        messages.error(request, "Passwords do not match.")
        return redirect("teacher_update_profile")

    request.user.set_password(new_password)
    request.user.save()
    update_session_auth_hash(request, request.user)

    request.session.pop("pw_otp", None)
    request.session.pop("pw_otp_sent_at", None)

    messages.success(request, "Password changed successfully.")
    return redirect("teacher_update_profile")

@login_required
def pending_students_partial(request):

    if request.user.role != "teacher":
        return JsonResponse(
            {"success": False},
            status=403
        )

    teacher = get_object_or_404(
        TeacherProfile,
        user=request.user
    )

    pending_students = BatchStudent.objects.filter(
        batch__assigned_teacher=teacher,
        batch__is_approved=True,
        is_approved=False
    ).select_related(
        "student",
        "student__user",
        "batch"
    ).order_by(
        "-created_at"
    )

    html = render_to_string(
        "core/partials/pending_students_rows.html",
        {
            "pending_students": pending_students
        },
        request=request
    )

    return JsonResponse({

        "success": True,

        "count": pending_students.count(),

        "html": html,

    })

@login_required
def live_student_approvals(request):

    if request.user.role != "teacher":
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    teacher = get_object_or_404(
        TeacherProfile,
        user=request.user
    )

    has_active_links = BatchRegistrationLink.objects.filter(
        batch__assigned_teacher=teacher,
        batch__is_approved=True,
        batch__ended_at__isnull=True,
        is_active=True
    ).exists()

    pending_students = BatchStudent.objects.filter(
        batch__assigned_teacher=teacher,
        batch__is_approved=True,
        is_approved=False
    ).select_related(
        "student",
        "student__user",
        "batch"
    ).order_by(
        "-created_at"
    )

    return render(
        request,
        "core/live_student_approvals.html",
        {
            "pending_students": pending_students,
            "has_active_links": has_active_links,
        }
    )

@login_required
def teacher_approved_batches(request):
    if request.user.role != "teacher":
        return render(request, "core/unauthorized.html", status=403)

    teacher = get_object_or_404(TeacherProfile, user=request.user)

    batches = list(
        Batch.objects.filter(
            assigned_teacher=teacher,
            is_approved=True,
            ended_at__isnull=True
        ).select_related(
            "course",
            "course__course_type",
            "assigned_teacher",
            "assigned_teacher__user"
        ).prefetch_related(
            "registration_links"
        ).order_by("-created_at")
    )

    attach_batch_link_and_qr(request, batches)

    return render(request, "core/teacher_approved_batches.html", {
        "teacher": teacher,
        "batches": batches,
        "has_student_profile": StudentProfile.objects.filter(user=request.user).exists(),
    })

@login_required
def student_dashboard(request):

    if request.user.role not in ["student", "admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    student_profile = get_object_or_404(
        StudentProfile.objects.select_related("user"),
        user=request.user
    )

    if not student_profile.is_profile_complete():
        return redirect("complete_profile")

    batch_students = BatchStudent.objects.filter(
        student=student_profile,
        is_approved=True
    ).select_related(
        "batch",
        "batch__course",
        "batch__course__course_type",
        "batch__assigned_teacher",
        "batch__assigned_teacher__user",
        "registration_link"
    ).order_by("-created_at")

    for item in batch_students:
        total_classes = ClassSession.objects.filter(
            batch=item.batch
        ).count()

        present_days = Attendance.objects.filter(
            session__batch=item.batch,
            student=student_profile,
            status="present"
        ).count()

        absent_days = Attendance.objects.filter(
            session__batch=item.batch,
            student=student_profile,
            status="absent"
        ).count()

        item.total_classes = total_classes
        item.present_days = present_days
        item.absent_days = absent_days

        if total_classes > 0:
            item.attendance_percentage = round((present_days / total_classes) * 100, 2)
        else:
            item.attendance_percentage = 0

    return render(request, "core/student_dashboard.html", {
        "student_profile": student_profile,
        "batch_students": batch_students,
    })

def _batch_attendance_context(student_profile, batch, selected_month):
    attendance_qs = Attendance.objects.filter(
        student=student_profile,
        session__batch=batch,
    ).select_related("session").order_by("-session__session_date")

    total_classes = attendance_qs.count()
    present_days  = attendance_qs.filter(status="present").count()
    absent_days   = attendance_qs.filter(status="absent").count()

    attendance_percentage = 0
    if total_classes > 0:
        attendance_percentage = round((present_days / total_classes) * 100, 2)

    available_months = []
    for a in attendance_qs:
        m = a.session.session_date.replace(day=1)
        if m not in available_months:
            available_months.append(m)

    if selected_month:
        year, month = selected_month.split("-")
        attendance_qs = attendance_qs.filter(
            session__session_date__year=year,
            session__session_date__month=month,
        )

    grouped_by_month = {}
    for a in attendance_qs:
        key = a.session.session_date.replace(day=1)
        grouped_by_month.setdefault(key, []).append(a)

    return {
        "batch": batch,
        "student_profile": student_profile,
        "available_months": available_months,
        "selected_month": selected_month,
        "grouped_by_month": grouped_by_month,
        "total_classes": total_classes,
        "present_days": present_days,
        "absent_days": absent_days,
        "attendance_percentage": attendance_percentage,
    }

@login_required
def student_batch_attendance(request, batch_id):
    student_profile = get_object_or_404(StudentProfile.objects.select_related("user"), user=request.user)
    batch = get_object_or_404(Batch.objects.select_related(
        "course", "course__course_type", "assigned_teacher", "assigned_teacher__user"), id=batch_id)
    get_object_or_404(BatchStudent, batch=batch, student=student_profile, is_approved=True)

    ctx = _batch_attendance_context(student_profile, batch, request.GET.get("month"))
    ctx["attendance_filter_url"] = reverse("student_batch_attendance", args=[batch.id])
    return render(request, "core/student_batch_attendance.html", ctx)

@login_required
def batch_student_attendance_admin(request, batch_id, student_id):
    batch = get_object_or_404(Batch.objects.select_related(
        "course", "course__course_type", "assigned_teacher", "assigned_teacher__user"), id=batch_id)

    if not can_manage_batch(request.user, batch):
        return HttpResponseForbidden("You are not allowed to view this attendance.")

    student_profile = get_object_or_404(StudentProfile.objects.select_related("user"), id=student_id)
    get_object_or_404(BatchStudent, batch=batch, student=student_profile)  # must belong to this batch

    ctx = _batch_attendance_context(student_profile, batch, request.GET.get("month"))
    ctx["attendance_filter_url"] = reverse("batch_student_attendance_admin", args=[batch.id, student_profile.id])
    return render(request, "core/student_batch_attendance.html", ctx)

@login_required
def create_class_session(request, batch_id):
    if request.user.role not in ["admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    batch = get_object_or_404(Batch, id=batch_id, is_approved=True)

    if request.user.role == "teacher":
        teacher = get_object_or_404(TeacherProfile, user=request.user)

        if batch.assigned_teacher != teacher:
            return render(request, "core/unauthorized.html", status=403)

    if request.method == "POST":
        # Get session date from the form (should be passed in the POST data)
        date = request.POST.get("date")

        if not date:
            messages.error(request, "Please select session date.")
            return redirect("create_class_session", batch_id=batch.id)

        # Create session, store the current timestamp for creation
        session, created = ClassSession.objects.get_or_create(
            batch=batch,
            session_date=date,  # Use session_date from the form
            defaults={"started_at": timezone.now(), "teacher": teacher}  # Set timestamp for session creation
        )

        # Ensure that attendance for approved students is created automatically for the session
        create_default_absent_attendance_for_session(session)

        if created:
            messages.success(request, "Class session created. All approved students are marked absent by default.")
        else:
            messages.info(request, "Class session already exists. Attendance list is ready.")

        return redirect("take_attendance_session", session_id=session.id)

    return render(request, "core/create_class_session.html", {
        "batch": batch,
        "today": timezone.now().date(),
    })

@login_required
def take_attendance_for_today(request, batch_id):

    if request.user.role not in ["admin", "teacher", "center_coordinator"]:
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    batch = get_object_or_404(
        Batch,
        id=batch_id,
        is_approved=True
    )

    attendance_user = request.user

    if request.user.role == "teacher":

        teacher_profile = get_object_or_404(
            TeacherProfile,
            user=request.user
        )

        # Teacher can access ONLY assigned batch
        if batch.assigned_teacher != teacher_profile:

            messages.error(
                request,
                "You are not assigned to this batch."
            )

            return render(
                request,
                "core/unauthorized.html",
                status=403
            )

    session_date = timezone.now().date()

    session_time = timezone.localtime().time()

    session, created = ClassSession.objects.get_or_create(
        batch=batch,
        session_date=session_date,
        session_time=session_time,
        defaults={
            "started_at": timezone.now(),
            "teacher": attendance_user
        }
    )

    if created:

        create_default_absent_attendance_for_session(session)

        messages.success(
            request,
            "Attendance session created successfully."
        )

    else:

        messages.info(
            request,
            "Attendance session already exists."
        )
    return redirect(
        "take_attendance_session",
        session_id=session.id
    )

@login_required
def edit_student_profile(request):

    student_profile = StudentProfile.objects.filter(
        user=request.user
    ).first()

    if not student_profile:
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    if request.method == "POST":

        # =========================
        # BASIC FIELDS
        # =========================

        full_name = request.POST.get(
            "full_name",
            ""
        ).strip()

        phone_number = request.POST.get(
            "phone_number",
            ""
        ).strip()

        address = request.POST.get(
            "address",
            ""
        ).strip()

        aadhar_no = request.POST.get(
            "aadhar_no",
            ""
        ).strip() or None

        pin_code = request.POST.get(
            "pin_code",
            ""
        ).strip() or None

        year_of_passing = request.POST.get(
            "year_of_passing",
            ""
        ).strip()

        current_password = request.POST.get(
            "current_password",
            ""
        )

        new_password = request.POST.get(
            "new_password",
            ""
        )

        confirm_password = request.POST.get(
            "confirm_password",
            ""
        )

        # =========================
        # PHOTO
        # =========================

        photo = request.FILES.get("photo")

        # =========================
        # VALIDATION
        # =========================

        if not full_name or not phone_number:

            messages.error(
                request,
                "Full name and phone number are required."
            )

            return redirect("edit_student_profile")

        if aadhar_no:

            if not aadhar_no.isdigit() or len(aadhar_no) != 12:

                messages.error(
                    request,
                    "Aadhaar number must be 12 digits."
                )

                return redirect("edit_student_profile")

        if pin_code:

            if not pin_code.isdigit() or len(pin_code) != 6:

                messages.error(
                    request,
                    "PIN code must be 6 digits."
                )

                return redirect("edit_student_profile")

        # =========================
        # UPDATE USER
        # =========================

        request.user.full_name = full_name
        request.user.save()

        # =========================
        # UPDATE STUDENT PROFILE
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

        student_profile.address = address or None

        student_profile.aadhar_no = aadhar_no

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

                return redirect(request.path)
        # =========================
        # SAVE PROFILE
        # =========================

        student_profile.save()

        # =========================
        # PASSWORD UPDATE
        # =========================

        if current_password or new_password or confirm_password:

            if not current_password:

                messages.error(
                    request,
                    "Enter current password."
                )

                return redirect("edit_student_profile")

            if not check_password(
                current_password,
                request.user.password
            ):

                messages.error(
                    request,
                    "Current password is incorrect."
                )

                return redirect("edit_student_profile")

            if not new_password or not confirm_password:

                messages.error(
                    request,
                    "New password and confirm password are required."
                )

                return redirect("edit_student_profile")

            if new_password != confirm_password:

                messages.error(
                    request,
                    "New passwords do not match."
                )

                return redirect("edit_student_profile")

            if len(new_password) < 6:

                messages.error(
                    request,
                    "Password must be at least 6 characters."
                )

                return redirect("edit_student_profile")

            request.user.set_password(new_password)
            request.user.save()

            messages.success(
                request,
                "Profile and password updated successfully. Please login again."
            )

            return redirect("/signout/")

        messages.success(
            request,
            "Profile updated successfully."
        )

        return redirect("student_dashboard")    

    return render(request, "core/edit_student_profile.html", {

        "student_profile": student_profile,
        "edit_user": request.user,
        "is_admin_edit": False,

    })

@login_required
def edit_student_profile_admin(request, student_id):

    if request.user.role not in ["admin","center_coordinator","teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    student_profile = get_object_or_404(
        StudentProfile.objects.select_related("user"),
        id=student_id
    )

    edit_user = student_profile.user

    next_url = (
        request.GET.get("next")
        or request.POST.get("next")
        or reverse("admin_student_approvals")
    )

    source_batch_id = (
        request.GET.get("source_batch_id")
        or request.POST.get("source_batch_id")
    )

    if source_batch_id in ["", "None", None]:
        source_batch_id = None

    back_text = "Back"

    # =========================
    # TEACHER ACCESS CHECK
    # =========================

    if request.user.role == "teacher":

        if not source_batch_id:
            return render(request, "core/unauthorized.html", status=403)

        teacher = get_object_or_404(
            TeacherProfile,
            user=request.user
        )

        get_object_or_404(
            BatchStudent,
            batch_id=source_batch_id,
            student=student_profile,
            batch__assigned_teacher=teacher,
            batch__is_approved=True
        )

    # =========================
    # ENROLLED BATCHES
    # =========================

    enrolled_batches = BatchStudent.objects.filter(
        student=student_profile
    ).select_related(
        "batch",
        "batch__course",
        "batch__course__course_type",
        "batch__assigned_teacher",
        "batch__assigned_teacher__user",
    )

    if request.user.role == "teacher" and source_batch_id is not None:
        if source_batch_id is not None:
            enrolled_batches = enrolled_batches.filter(
                batch_id=source_batch_id
            )

    # =========================
    # POST REQUEST
    # =========================

    if request.method == "POST":
        delete_document = request.POST.get("delete_document")

        if delete_document:

            if request.user.role not in ["admin", "teacher"]:
                return render(request, "core/unauthorized.html", status=403)

            deletable_docs = {"photo", "signature", "aadhar_card", "apaar_card", "latest_marksheet", "caste_certificate"}

            if delete_document in deletable_docs:

                file_field = getattr(student_profile, delete_document)

                if file_field:
                    file_field.delete(save=True)   # removes file from storage + clears the field

                messages.success(
                    request,
                    f"{delete_document.replace('_', ' ').title()} deleted. "
                    "The student can now upload a new one."
                )

            else:
                messages.error(request, "Invalid document.")

            return redirect(
                f"{request.path}?next={next_url}&source_batch_id={source_batch_id or ''}"
            )
        
        full_name = request.POST.get(
            "full_name",
            ""
        ).strip()

        phone_number = request.POST.get(
            "phone_number",
            ""
        ).strip()

        aadhar_no = request.POST.get(
            "aadhar_no",
            ""
        ).strip() or None

        pin_code = request.POST.get(
            "pin_code",
            ""
        ).strip() or None

        year_of_passing = request.POST.get(
            "year_of_passing",
            ""
        ).strip()

        # =========================
        # PHOTO
        # =========================

        photo = request.FILES.get("photo")

        # =========================
        # VALIDATIONS
        # =========================

        if not full_name or not phone_number:

            messages.error(
                request,
                "Full name and phone number are required."
            )

            return redirect(
                f"{request.path}?next={next_url}&source_batch_id={source_batch_id or ''}"
            )

        if aadhar_no:

            if not aadhar_no.isdigit() or len(aadhar_no) != 12:

                messages.error(
                    request,
                    "Aadhaar number must be 12 digits."
                )

                return redirect(
                    f"{request.path}?next={next_url}&source_batch_id={source_batch_id or ''}"
                )

        if pin_code:

            if not pin_code.isdigit() or len(pin_code) != 6:

                messages.error(
                    request,
                    "PIN code must be 6 digits."
                )

                return redirect(
                    f"{request.path}?next={next_url}&source_batch_id={source_batch_id or ''}"
                )

        # =========================
        # UPDATE USER MODEL
        # =========================

        edit_user.full_name = full_name

        if edit_user.role not in ["admin", "teacher"]:
            edit_user.role = "student"

        edit_user.save()

        # =========================
        # UPDATE STUDENT PROFILE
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

        student_profile.address = request.POST.get(
            "address",
            ""
        ).strip() or None

    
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

                return redirect(request.path)
        student_profile.save()

        messages.success(
            request,
            "Profile updated successfully."
        )

        return redirect(next_url)

    # =========================
    # RENDER PAGE
    # =========================
    return render(request, "core/edit_student_profile.html", {

        "student_profile": student_profile,
        "edit_user": edit_user,
        "is_admin_edit": True,
        "batch_id": source_batch_id,
        "source_batch_id": source_batch_id,
        "enrolled_batches": enrolled_batches,
        "next_url": next_url,
        "back_text": back_text,
        "can_delete_docs": request.user.role in ["admin", "teacher"],

    })
    
@login_required
def toggle_batch_student_status(request, batch_student_id):

    batch_student = get_object_or_404(
        BatchStudent,
        id=batch_student_id
    )

    if batch_student.status == "active":
        batch_student.status = "inactive"
    else:
        batch_student.status = "active"

    batch_student.save(update_fields=["status"])

    messages.success(
        request,
        f"Student status changed to {batch_student.status.title()}"
    )

    return redirect(request.GET.get("next", "batches:students_list"))
    
@login_required
def remove_student_from_batch_admin(request, student_id, batch_student_id):
    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    next_url = request.POST.get("next") or reverse("admin_student_approvals")

    batch_student = get_object_or_404(
        BatchStudent,
        id=batch_student_id,
        student_id=student_id
    )

    if request.method == "POST":
        batch_student.delete()
        messages.success(request, "Student removed from batch successfully.")

    return redirect(next_url)
       
@login_required
def batch_sessions(request, batch_id):
    if request.user.role not in ["admin","center_coordinator", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    batch = get_object_or_404(Batch, id=batch_id, is_approved=True)

    if request.user.role == "teacher":
        teacher = get_object_or_404(TeacherProfile, user=request.user)

        if batch.assigned_teacher != teacher:
            return render(request, "core/unauthorized.html", status=403)

    sessions = ClassSession.objects.filter(batch=batch).order_by("-session_date")  

    return render(request, "core/batch_sessions.html", {
        "batch": batch,
        "sessions": sessions,
    })

@login_required
def take_attendance_session(request, session_id):

    if request.user.role not in ["admin","center_coordinator", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    session = get_object_or_404(
        ClassSession.objects.select_related(
            "batch",
            "batch__course",
            "batch__course__course_type",
            "batch__assigned_teacher",
            "batch__assigned_teacher__user",
        ),
        id=session_id
    )

    batch = session.batch

    if request.user.role == "teacher":

        teacher = get_object_or_404(
            TeacherProfile,
            user=request.user
        )

        if batch.assigned_teacher != teacher:
            return render(
                request,
                "core/unauthorized.html",
                status=403
            )

    approved_batch_students = BatchStudent.objects.filter(
        batch=batch,
        is_approved=True
    ).select_related(
        "student",
        "student__user"
    ).order_by("student__user__full_name")

    # Default: create absent attendance if not already created
    for batch_student in approved_batch_students:

        Attendance.objects.get_or_create(
            session=session,
            student=batch_student.student,
            defaults={
                "status": "absent"
            }
        )

    # Save submitted attendance
    if request.method == "POST":

        for batch_student in approved_batch_students:

            student = batch_student.student

            status = request.POST.get(
                f"status_{student.id}",
                "absent"
            )

            if status not in ["present", "absent"]:
                status = "absent"

            Attendance.objects.update_or_create(
                session=session,
                student=student,
                defaults={
                    "status": status,
                    "marked_by": request.user,
                }
            )

        messages.success(
            request,
            "Attendance saved successfully."
        )

        return redirect(
            "batch_sessions",
            batch_id=batch.id
        )

    # Read saved attendance status
    attendance_map = {
        attendance.student_id: attendance.status
        for attendance in Attendance.objects.filter(
            session=session
        )
    }

    attendance_rows = []

    for batch_student in approved_batch_students:

        student = batch_student.student

        attendance_rows.append({
            "student": student,
            "status": attendance_map.get(
                student.id,
                "absent"
            )
        })

    return render(
        request,
        "core/take_attendance.html",
        {
            "session": session,
            "batch": batch,
            "attendance_rows": attendance_rows,
        }
    )

@login_required
def delete_class_session(request, session_id):
    if request.user.role not in ["admin","center_coordinator","teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    session = get_object_or_404(
        ClassSession.objects.select_related(
            "batch",
            "batch__assigned_teacher"
        ),
        id=session_id
    )

    if request.user.role == "teacher":
        teacher = get_object_or_404(
            TeacherProfile,
            user=request.user
        )

        if session.batch.assigned_teacher != teacher:
            return render(request, "core/unauthorized.html", status=403)

    batch_id = session.batch.id

    session.delete()

    messages.success(request, "Class session deleted successfully.")

    return redirect("batch_sessions", batch_id=batch_id)

@login_required
def admin_teachers(request):
    if request.user.role == ["admin","center_coordinator"]:
        return render(request, "core/unauthorized.html", status=403)

    teachers_qs = TeacherProfile.objects.select_related("user").prefetch_related(
        "batches", "batches__course", "batches__course__course_type"
    ).order_by("user__full_name")
    
    q = request.GET.get("q", "").strip()
    if q:
        teachers_qs = teachers_qs.filter(
            Q(user__full_name__icontains=q)
            | Q(user__email__icontains=q)
            | Q(employee_id__icontains=q)
            | Q(department__icontains=q)
        )

    total_teachers = teachers_qs.count
    paginator = Paginator(teachers_qs, 10)
    page_obj = paginator.get_page(request.GET.get("page", 1))

    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if is_ajax:
        html = render_to_string(
            "core/partials/_teacher_cards.html",
            {"teachers": page_obj.object_list},
            request=request,
        )
        return JsonResponse({
            "html": html,
            "has_next": page_obj.has_next(),
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
            "total_count": paginator.count,
        })

    return render(request, "core/admin_teachers.html", {
        "teachers": page_obj.object_list,
        "total_teachers": total_teachers,
        "has_next": page_obj.has_next(),
        "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
        "total_count": paginator.count,
        "query": q,
    })


@login_required
def statistics_dashboard(request):

    user = request.user

    # -----------------------------
    # BASE QUERY SETS
    # -----------------------------
    student_qs = StudentProfile.objects.all()
    batch_student_qs = BatchStudent.objects.filter(
    is_approved=True
    )
    batch_qs = Batch.objects.all()

    # -----------------------------
    # ROLE FILTERING
    # -----------------------------

    if user.role == "center_coordinator":

        coordinator = CenterCoordinatorProfile.objects.filter(
            user=user
        ).prefetch_related("centres").first()

        if not coordinator:
            return render(request, "core/unauthorized.html", status=403)

        centres = coordinator.centres.all()

        student_qs = StudentProfile.objects.filter(
            batch_students__batch__centre__in=centres
        ).distinct()

        batch_student_qs = batch_student_qs.filter(
            batch__centre__in=centres
        )

        batch_qs = batch_qs.filter(
            centre__in=centres
        )

    elif user.role == "teacher":

        teacher = TeacherProfile.objects.filter(user=user).first()

        if not teacher:
            return render(request, "core/unauthorized.html", status=403)

        student_qs = StudentProfile.objects.filter(
            batch_students__batch__assigned_teacher=teacher
        ).distinct()

        batch_student_qs = batch_student_qs.filter(
            batch__assigned_teacher=teacher
        )

        batch_qs = batch_qs.filter(
            assigned_teacher=teacher
        )

    elif user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    # -----------------------------
    # STUDENT STATS
    # -----------------------------
    total_students = batch_student_qs.count()

    male_count = batch_student_qs.filter(student__gender__iexact="Male").count()
    female_count = batch_student_qs.filter(student__gender__iexact="Female").count()

    other_count = total_students - male_count - female_count

    ur_obc_count = batch_student_qs.filter(student__category__in=["General", "OBC"]).count()
    sc_count = batch_student_qs.filter(student__category="SC").count()
    st_count = batch_student_qs.filter(student__category="ST").count()

    # -----------------------------
    # INSTITUTE STATS
    # -----------------------------
    institute_stats = (
        batch_student_qs
        .exclude(student__institute_name__isnull=True)
        .exclude(student__institute_name="")
        .values("student__institute_name")
        .annotate(total=Count("id"))
        .order_by("-total")
    )

    # -----------------------------
    # COURSE STATS
    # -----------------------------
    course_stats = (
        batch_student_qs
        .values("batch__course__name")
        .annotate(total=Count("student"))
        .order_by("-total")
    )

    batch_stats = (
        batch_student_qs
        .values("batch__name")
        .annotate(total=Count("student"))
        .order_by("-total")
    )

    course_type_stats = (
        batch_student_qs
        .values("batch__course__course_type__name")
        .annotate(total=Count("student"))
        .order_by("-total")
    )

    # -----------------------------
    # FORMAT LABELS
    # -----------------------------
    institute_labels = [r["student__institute_name"] for r in institute_stats]
    institute_counts = [r["total"] for r in institute_stats]

    course_labels = [r["batch__course__name"] for r in course_stats if r["batch__course__name"]]
    course_counts = [r["total"] for r in course_stats if r["batch__course__name"]]

    batch_labels = [r["batch__name"] for r in batch_stats if r["batch__name"]]
    batch_counts = [r["total"] for r in batch_stats if r["batch__name"]]

    course_type_labels = [
        r["batch__course__course_type__name"]
        for r in course_type_stats
        if r["batch__course__course_type__name"]
    ]

    course_type_counts = [
        r["total"]
        for r in course_type_stats
        if r["batch__course__course_type__name"]
    ]

    # -----------------------------
    # CONTEXT
    # -----------------------------
    context = {
        "total_students": total_students,

        # gender
        "male_count": male_count,
        "female_count": female_count,
        "other_count": other_count,

        # category
        "ur_obc_count": ur_obc_count,
        "sc_count": sc_count,
        "st_count": st_count,

        # institute
        "institute_labels": institute_labels,
        "institute_counts": institute_counts,

        # course
        "course_labels": course_labels,
        "course_counts": course_counts,

        # batch
        "batch_labels": batch_labels,
        "batch_counts": batch_counts,

        # course type
        "course_type_labels": course_type_labels,
        "course_type_counts": course_type_counts,
    }

    return render(request, "core/statistics_dashboard.html", context)  
@login_required
def admin_teacher_detail(request, teacher_id):
    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    teacher = get_object_or_404(TeacherProfile, id=teacher_id)

    assigned_batches = Batch.objects.filter(assigned_teacher=teacher)

    pending_batches = Batch.objects.filter(
        assigned_teacher=teacher,
        is_approved=False
    ) if hasattr(Batch, "is_approved") else Batch.objects.none()

    if request.method == "POST":
        form = TeacherProfileUpdateForm(request.POST, instance=teacher, can_edit_email=True)

        if form.is_valid():
            form.save()
            messages.success(request, "Teacher profile updated successfully.")
            return redirect("admin_teacher_detail", teacher_id=teacher.id)
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = TeacherProfileUpdateForm(instance=teacher, can_edit_email=True)
        
    return render(request, "core/admin_teacher_detail.html", {
        "teacher": teacher,
        "form": form,
        "assigned_batches": assigned_batches,
        "pending_batches": pending_batches,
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
    ).order_by("student__user__id")

    # NEW — optionally narrow to specific students
    raw_ids = request.GET.get("student_ids", "").strip()
    if raw_ids:
        id_list = [int(x) for x in raw_ids.split(",") if x.strip().isdigit()]
        if id_list:
            batch_students = batch_students.filter(student__id__in=id_list)

    back_url = request.GET.get("next") or reverse("batch_student_list", args=[batch.id])

    return render(request, "core/print_admission_form_pdf.html", {
        "batch": batch,
        "batch_students": batch_students,
        "back_url": back_url,
    })
     
def unauthorized(request):
    return render(request, "core/unauthorized.html", status=403)


@login_required
def edit_attendance_session(request, session_id):

    session = get_object_or_404(
        ClassSession.objects.select_related(
            "batch"
        ),
        id=session_id
    )

    batch = session.batch

    if request.user.role == "teacher":

        teacher = get_object_or_404(
            TeacherProfile,
            user=request.user
        )

        if batch.assigned_teacher != teacher:

            return render(
                request,
                "core/unauthorized.html",
                status=403
            )

    if request.method == "POST":

        form = AttendanceSessionEditForm(
            request.POST,
            instance=session
        )

        if form.is_valid():

            form.save()

            messages.success(
                request,
                "Session updated successfully."
            )

            return redirect(
                "take_attendance_session",
                session_id=session.id
            )

    else:

        form = AttendanceSessionEditForm(
            instance=session
        )

    return render(
        request,
        "core/edit_attendance_session.html",
        {
            "session": session,
            "form": form,
        }
    )


@login_required
@require_POST
def save_subscription(request):
    data = json.loads(request.body)
    keys = data.get("keys", {})
    PushSubscription.objects.update_or_create(
        endpoint=data["endpoint"],
        defaults={
            "user": request.user,
            "p256dh": keys.get("p256dh", ""),
            "auth": keys.get("auth", ""),
        },
    )
    return JsonResponse({"ok": True})


from .forms import ComposeEmailForm
from .utils.email import send_custom_email

def _compose_email(request, recipients, heading, recipients_display):
    next_url = request.GET.get("next") or request.POST.get("next") or "/"

    if request.method == "POST":
        form = ComposeEmailForm(request.POST)
        if form.is_valid():
            sent = send_custom_email(
                subject=form.cleaned_data["subject"],
                body=form.cleaned_data["body"],
                recipients=recipients,
            )
            if sent:
                messages.success(request, "Email sent successfully.")
            else:
                messages.error(request, "No valid recipients — nothing was sent.")
            return redirect(next_url)
    else:
        form = ComposeEmailForm()

    return render(request, "core/compose_email.html", {
        "form": form,
        "heading": heading,
        "recipients_display": recipients_display,
        "next_url": next_url,
    })
@login_required
def compose_email_student(request, student_id):
    if request.user.role not in ["admin","center_coordinator","teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    student = get_object_or_404(StudentProfile, id=student_id)
    recipients = [student.user.email]

    next_url = request.GET.get("next") or request.POST.get("next") or "/"

    if request.method == "POST":
        form = ComposeEmailForm(request.POST, request.FILES)
        if form.is_valid():
            sent = send_custom_email(
                subject=form.cleaned_data["subject"],
                body=form.cleaned_data["body"],
                recipients=recipients,
                attachments=form.cleaned_data.get("attachments"),
            )
            if sent:
                messages.success(request, "Email sent successfully.")
            else:
                messages.error(request, "No valid recipients — nothing was sent.")
            return redirect(next_url)
    else:
        form = ComposeEmailForm()

    return render(request, "core/compose_email.html", {
        "form": form,
        "heading": f"Email {student.user.full_name}",
        "recipients_display": student.user.email,
        "next_url": next_url,
    })


def offline(request):
    return render(request, "offline.html")


@login_required
def view_student_profile(request, student_id):
    student_profile = get_object_or_404(
        StudentProfile.objects.select_related("user"),
        id=student_id,
    )

    approval = None
    approval_id = request.GET.get("approval")
    if approval_id:
        approval = (
            BatchStudent.objects
            .select_related("batch", "batch__assigned_teacher", "batch__assigned_teacher__user")
            .filter(id=approval_id, is_approved=False)
            .first()
        )
        if approval and (approval.student_id != student_profile.id
                         or not can_manage_batch(request.user, approval.batch)):
            approval = None

    return render(request, "core/edit_student_profile.html", {
        "student_profile": student_profile,
        "edit_user": student_profile.user,
        "view_only": True,
        "can_delete_docs": False,
        "review_approval": approval,
        "next_url": request.GET.get("next", ""),
    })


def _redirect_after_action(request, default):
    next_url = request.POST.get("next") or request.GET.get("next")
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}
    ):
        return redirect(next_url)
    return redirect(default)

from datetime import date   # make sure this import exists

def get_public_batches(request):
    today = timezone.localdate()

    batches = (
        Batch.objects
        .filter(is_approved=True, ended_at__isnull=True)
        .filter(Q(end_date__isnull=True) | Q(end_date__gte=today))
        .select_related("course", "course__course_type", "centre")
        .prefetch_related("registration_links")
        .annotate(
            student_count=Count(
                "batch_students",
                filter=Q(batch_students__is_approved=True),
            )
        )
        .order_by("start_date")
    )

    ongoing, upcoming = [], []

    for batch in batches:
        links = list(batch.registration_links.all())
        active_link = next((l for l in links if l.is_active), None)

        batch.is_registration_open = active_link is not None
        batch.register_url = (
            reverse("student_email_otp_entry", args=[active_link.token])
            if active_link else None
        )

        if active_link:
            batch.reg_status = "open"
        elif links:
            batch.reg_status = "closed"
        else:
            batch.reg_status = "not_opened"

        if batch.start_date and batch.start_date <= today:
            ongoing.append(batch)
        else:
            upcoming.append(batch)
            
    ongoing.sort(key=lambda b: (0 if b.is_registration_open else 1, b.start_date or date.max))
    upcoming.sort(key=lambda b: (0 if b.is_registration_open else 1, b.start_date or date.max))

    return {"ongoing_batches": ongoing, "upcoming_batches": upcoming}
=======
import base64
from io import BytesIO
import io
import zipfile

import qrcode
from batches.models import Centre
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import check_password
from teachers.models import TeacherProfile
from batches.forms import TeacherBatchCreateForm
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from datetime import date
from django.utils.crypto import get_random_string
import time
from core.utils.email import send_html_email

import os

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.exceptions import ValidationError
from django.utils import timezone

from django.http import HttpResponse, HttpResponseForbidden

from django.template.loader import render_to_string


from batches.models import Batch, BatchStudent, BatchRegistrationLink
from batches.forms import BatchCreateForm,TeacherBatchCreateForm

from teachers.models import TeacherProfile
from teachers.forms import TeacherProfileUpdateForm

from students.models import StudentProfile

from courses.models import Course, CourseType
from courses.forms import CourseCreateForm

from class_sessions.models import ClassSession
from attendance.models import Attendance

from batches.forms import CentreForm
from django.db.models import Count, Q, Prefetch

from django.core.exceptions import ValidationError
from .forms import AttendanceSessionEditForm

from django.core.mail import EmailMultiAlternatives
from django.utils.html import strip_tags
from django.conf import settings

from django.core.paginator import Paginator
from django.http import JsonResponse

import json
from .models import PushSubscription
from django.views.decorators.http import require_POST
from django.contrib.staticfiles import finders
from students.utils import process_uploaded_photo
from django.utils.http import url_has_allowed_host_and_scheme
from django.contrib.auth import update_session_auth_hash

PW_OTP_VALID_SECONDS = 600   # 10 minutes
PW_OTP_RESEND_SECONDS = 60


def service_worker(request):
    path = finders.find("sw.js")
    if not path:
        raise Http404("sw.js not found")
    with open(path, encoding="utf-8") as f:
        return HttpResponse(f.read(), content_type="application/javascript")

        
def preview_otp_email(request):
    if not settings.DEBUG:
        from django.http import Http404
        raise Http404()

    context = {
        "otp": "000000",
        "email": "student@example.com",
        "valid_minutes": 0,
        "site_name": "AMS - NIELIT Agartala",
        "site": "https://ams.nielitagt.in",
    }
    return render(request, "emails/otp_registration.html", context)

def index(request):
    context = {"enable_output_css": True}
    context.update(get_public_batches(request))
    return render(request, "core/index.html", context)

@login_required
def create_course_type(request):
    if request.user.role != "admin":
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        is_active = request.POST.get("is_active") == "on"

        if not name:
            messages.error(
                request,
                "Course type name is required."
            )

        elif CourseType.objects.filter(name__iexact=name).exists():
            messages.error(
                request,
                "Course type already exists."
            )

        else:
            CourseType.objects.create(
                name=name,
                is_active=is_active
            )

            messages.success(
                request,
                "Course type created successfully."
            )

            return redirect("create_course_type")

    course_types = CourseType.objects.all().order_by("-id")

    context = {
        "course_types": course_types,
    }

    return render(
        request,
        "core/create_course_type.html",
        context
    )

@login_required
def create_course(request):
    if request.user.role != "admin":
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    course_form = CourseCreateForm()

    if request.method == "POST":
        course_form = CourseCreateForm(request.POST)

        if course_form.is_valid():
            course_form.save()

            messages.success(
                request,
                "Course created successfully."
            )
            return redirect("create_course")

        else:
            messages.error(
                request,
                "Please correct the course form errors."
            )

    # ADD THIS
    courses = Course.objects.select_related(
        "course_type"
    ).order_by("-created_at")

    context = {
        "course_form": course_form,
        "courses": courses,  # ADD THIS
    }

    return render(
        request,
        "core/create_course.html",
        context
    )
def toggle_course_status(request, course_id):
    if request.user.role != "admin":
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    course = get_object_or_404(Course, id=course_id)

    course.is_active = not course.is_active
    course.save()

    messages.success(
        request,
        f"{course.name} status updated successfully."
    )

    return redirect("create_course")
@login_required
def create_batch(request):

    # ---------- FORM SELECTION ----------
    if request.user.role == "admin":
        batch_form = BatchCreateForm()

    elif request.user.role == "teacher":
        batch_form = TeacherBatchCreateForm()

    else:

        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    # ---------- POST ----------
    if request.method == "POST":

        # ADMIN
        if request.user.role == "admin":

            batch_form = BatchCreateForm(request.POST)

            if batch_form.is_valid():

                batch = batch_form.save(commit=False)

                if not batch.assigned_teacher:

                    messages.error(
                        request,
                        "Please assign a teacher."
                    )

                    return redirect("create_batch")

                if batch.assigned_teacher.user.role != "teacher":

                    messages.error(
                        request,
                        "Invalid teacher selected."
                    )

                    return redirect("create_batch")

                batch.is_approved = True

                batch.save()

                messages.success(
                    request,
                    "Batch created successfully."
                )

                return redirect("admin_dashboard")

            else:

                messages.error(
                    request,
                    "Please correct the batch form errors."
                )


        # TEACHER
        elif request.user.role == "teacher":

            teacher = get_object_or_404(
                TeacherProfile,
                user=request.user
            )

            batch_form = TeacherBatchCreateForm(request.POST)

            if batch_form.is_valid():

                batch = batch_form.save(commit=False)

                batch.assigned_teacher = teacher

                batch.is_approved = False

                batch.save()

                messages.success(
                    request,
                    "Batch request submitted for admin approval."
                )

                return redirect("teacher_dashboard")

            else:

                messages.error(
                    request,
                    "Please correct the batch form errors."
                )


    # ---------- FALLBACK ----------
    context = {
        "batch_form": batch_form,
    }

    return render(
        request,
        "core/create_batch.html",
        context
    )

def can_manage_batch(user, batch):
    if not user.is_authenticated:
        return False

    if user.role == "admin":
        return True

    if user.role == "teacher" and batch.assigned_teacher and batch.assigned_teacher.user == user:
        return True

    return False

def create_default_absent_attendance_for_session(session):
    approved_students = BatchStudent.objects.filter(
        batch=session.batch,
        is_approved=True
    ).select_related("student")

    for batch_student in approved_students:
        Attendance.objects.get_or_create(
            session=session,
            student=batch_student.student,
            defaults={"status": "absent"}
        )


def mark_previous_sessions_absent(batch_student):
    join_date = timezone.now().date()

    previous_sessions = ClassSession.objects.filter(
    batch=batch_student.batch,
    session_date__lt=join_date  # Corrected from 'date' to 'session_date'
    )
    for session in previous_sessions:
        Attendance.objects.get_or_create(
            session=session,
            student=batch_student.student,
            defaults={"status": "absent"}
        )

def attach_batch_link_and_qr(request, batches):
    for batch in batches:
        batch.registration_url = None
        batch.qr_code = None

        active_link = BatchRegistrationLink.objects.filter(
            batch=batch,
            is_active=True
        ).first()

        batch.active_link = active_link

        if active_link:
            registration_url = request.build_absolute_uri(
                reverse("student_email_otp_entry", args=[active_link.token])
            )
            if not settings.DEBUG:
                registration_url = registration_url.replace("http://", "https://")

            qr = qrcode.make(registration_url)
            buffer = BytesIO()
            qr.save(buffer, format="PNG")

            batch.registration_url = registration_url
            batch.qr_code = base64.b64encode(buffer.getvalue()).decode("utf-8")

    return batches

@login_required
def admin_dashboard(request):

    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    batches = Batch.objects.filter(
        is_approved=True,
        ended_at__isnull=True
    ).select_related(
        "course",
        "course__course_type",
        "assigned_teacher",
        "assigned_teacher__user",
    ).annotate(
        student_count=Count(
            "batch_students",
            filter=Q(batch_students__is_approved=True)
        )
    ).order_by("-created_at")[:5]


    for batch in batches:

        batch.registration_url = None

        batch.qr_code = None

        active_link = BatchRegistrationLink.objects.filter(
            batch=batch,
            is_active=True
        ).first()

        batch.active_link = active_link

        if active_link:

            registration_url = request.build_absolute_uri(
                reverse(
                    "student_email_otp_entry",
                    args=[active_link.token]
                )
            )
            if not settings.DEBUG:
                registration_url = registration_url.replace("http://", "https://")

            qr = qrcode.make(registration_url)

            buffer = BytesIO()

            qr.save(buffer, format="PNG")

            batch.registration_url = registration_url

            batch.qr_code = base64.b64encode(
                buffer.getvalue()
            ).decode("utf-8")

    teachers = TeacherProfile.objects.select_related(
        "user"
    ).prefetch_related(
        Prefetch(
            "batches",
            queryset=Batch.objects.filter(ended_at__isnull=True).select_related(
                "course", "course__course_type"
            ),
            to_attr="active_batches",
        ),
    ).order_by("-id")[:3]

    summary = {

        "total_courses": Course.objects.count(),

        "total_batches": Batch.objects.filter(
            ended_at__isnull=True
        ).count(),

        "total_archived_batches": Batch.objects.filter(
            ended_at__isnull=False
        ).count(),

        "total_pending_batches": Batch.objects.filter(
            is_approved=False
        ).count(),

        "total_pending_students": BatchStudent.objects.filter(
            is_approved=False
        ).count(),

        "total_teachers": TeacherProfile.objects.count(),

        "total_students": StudentProfile.objects.count(),
    }
    has_student_profile = StudentProfile.objects.filter(
        user=request.user
    ).exists()

    context = {

        "summary": summary,

        "batches": batches,

        "teachers": teachers,

        "has_student_profile": has_student_profile,
    }

    return render(
        request,
        "core/admin_dashboard.html",
        context
    )

@login_required
def admin_batch_approvals(request):
    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    pending_batches = Batch.objects.filter(is_approved=False).select_related(
        "course",
        "course__course_type",
        "assigned_teacher",
        "assigned_teacher__user",
    )

    return render(
        request,
        "core/admin_batch_approvals.html",
        {
            "pending_batches": pending_batches,
            "has_student_profile": StudentProfile.objects.filter(user=request.user).exists(),
        }
    )

@login_required
def admin_approved_batches(request):

    if request.user.role not in ["admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    centres = Centre.objects.all().order_by("centre_name")

    batches_qs = Batch.objects.filter(
        is_approved=True,
        ended_at__isnull=True
    ).select_related(
        "centre",
        "course",
        "course__course_type",
        "assigned_teacher",
        "assigned_teacher__user",
    ).prefetch_related(
        "registration_links"
    ).annotate(
        student_count=Count(
            "batch_students",
            filter=Q(batch_students__is_approved=True)
        ),
        inactive_student_count=Count(
            "batch_students",
            filter=Q(
                batch_students__is_approved=True,
                batch_students__status="inactive"
            )
        )
    ).order_by("-created_at")

    if request.user.role == "teacher":
        teacher = get_object_or_404(TeacherProfile, user=request.user)
        batches_qs = batches_qs.filter(assigned_teacher=teacher)

    search = request.GET.get("search")
    centre_id = request.GET.get("center")
    from_date = request.GET.get("from_date")
    to_date = request.GET.get("to_date")

    if search:
        batches_qs = batches_qs.filter(name__icontains=search)
    if centre_id:
        batches_qs = batches_qs.filter(centre_id=centre_id)
    if from_date:
        batches_qs = batches_qs.filter(created_at__date__gte=from_date)
    if to_date:
        batches_qs = batches_qs.filter(created_at__date__lte=to_date)

    paginator = Paginator(batches_qs, 10)
    page_obj = paginator.get_page(request.GET.get("page", 1))

    # Build QR codes ONLY for batches on the current page
    batches_page = list(page_obj.object_list)

    for batch in batches_page:

        batch.registration_url = None
        batch.qr_code = None
    
        # WhatsApp QR
        batch.whatsapp_qr = None
    
        if batch.whatsapp_link:
            whatsapp_qr = qrcode.make(batch.whatsapp_link)
    
            whatsapp_buffer = BytesIO()
            whatsapp_qr.save(whatsapp_buffer, format="PNG")
    
            batch.whatsapp_qr = base64.b64encode(
                whatsapp_buffer.getvalue()
            ).decode("utf-8")
    
        active_link = BatchRegistrationLink.objects.filter(
            batch=batch,
            is_active=True
        ).first()
    
        batch.active_link = active_link
    
        if active_link:
            registration_url = request.build_absolute_uri(
                reverse("student_email_otp_entry", args=[active_link.token])
            )
            if not settings.DEBUG:
                registration_url = registration_url.replace("http://", "https://")
    
            qr = qrcode.make(registration_url)
    
            buffer = BytesIO()
            qr.save(buffer, format="PNG")
    
            batch.registration_url = registration_url
            batch.qr_code = base64.b64encode(
                buffer.getvalue()
            ).decode("utf-8")

    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if is_ajax:
        html = render_to_string(
            "core/partials/_batch_cards.html",
            {"batches": batches_page},
            request=request,
        )
        return JsonResponse({
            "html": html,
            "has_next": page_obj.has_next(),
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
            "total_count": paginator.count,
        })

    return render(
        request,
        "core/admin_approved_batches.html",
        {
            "batches": batches_page,
            "centres": centres,
            "has_next": page_obj.has_next(),
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
            "total_count": paginator.count,
            "has_student_profile": StudentProfile.objects.filter(
                user=request.user
            ).exists(),
        }
    )

@login_required
def admin_batches_print(request):

    if request.user.role not in ["admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    batches_qs = Batch.objects.filter(
        is_approved=True,
        ended_at__isnull=True
    ).select_related(
        "centre",
        "course",
        "course__course_type",
        "assigned_teacher",
        "assigned_teacher__user",
    ).annotate(
        student_count=Count(
            "batch_students",
            filter=Q(batch_students__is_approved=True)
        )
    ).order_by("-created_at")

    if request.user.role == "teacher":
        teacher = get_object_or_404(TeacherProfile, user=request.user)
        batches_qs = batches_qs.filter(assigned_teacher=teacher)

    # Carry over the same filters from the main page
    search = request.GET.get("search")
    centre_id = request.GET.get("center")
    from_date = request.GET.get("from_date")
    to_date = request.GET.get("to_date")

    if search:
        batches_qs = batches_qs.filter(name__icontains=search)
    if centre_id:
        batches_qs = batches_qs.filter(centre_id=centre_id)
    if from_date:
        batches_qs = batches_qs.filter(created_at__date__gte=from_date)
    if to_date:
        batches_qs = batches_qs.filter(created_at__date__lte=to_date)

    return render(
        request,
        "core/admin_batches_print.html",
        {
            "batches": batches_qs,
            "total_count": batches_qs.count(),
        }
    )

def unauthorized(request):
    return render(request, "core/unauthorized.html", status=403)

@login_required
def admin_student_approvals(request):

    # =========================
    # ALLOW ONLY ADMIN + TEACHER
    # =========================
    if request.user.role not in ["admin", "teacher"]:
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    search = request.GET.get("search", "").strip()

    selected_batch_id = request.GET.get("batch", "").strip()

    # =========================
    # ADMIN
    # =========================
    if request.user.role == "admin":

        approved_batches = Batch.objects.filter(
            is_approved=True
        ).select_related(
            "course",
            "course__course_type",
            "assigned_teacher__user"
        )

        pending_students = BatchStudent.objects.filter(
            is_approved=False,
            batch__is_approved=True
        ).select_related(
            "student__user",
            "batch",
            "batch__course",
            "batch__course__course_type",
            "batch__assigned_teacher__user"
        )

        all_students = StudentProfile.objects.select_related(
            "user"
        ).all()

    # =========================
    # TEACHER
    # =========================
    else:

        teacher = get_object_or_404(
            TeacherProfile,
            user=request.user
        )

        approved_batches = Batch.objects.filter(
            is_approved=True,
            assigned_teacher=teacher
        ).select_related(
            "course",
            "course__course_type",
            "assigned_teacher__user"
        )

        pending_students = BatchStudent.objects.filter(
            is_approved=False,
            batch__is_approved=True,
            batch__assigned_teacher=teacher
        ).select_related(
            "student__user",
            "batch",
            "batch__course",
            "batch__course__course_type",
            "batch__assigned_teacher__user"
        )

        all_students = StudentProfile.objects.filter(
            batch_students__batch__assigned_teacher=teacher
        ).select_related(
            "user"
        ).distinct()

    all_students = all_students.exclude(
        id__in=pending_students.values_list("student_id", flat=True)
    )

    # =========================
    # SEARCH FILTER
    # =========================
    if search:

        pending_students = pending_students.filter(
            Q(student__user__full_name__icontains=search) |
            Q(student__user__email__icontains=search) |
            Q(student__phone_number__icontains=search) |
            Q(batch__name__icontains=search) |
            Q(batch__course__name__icontains=search)
        )

        all_students = all_students.filter(
            Q(user__full_name__icontains=search) |
            Q(user__email__icontains=search) |
            Q(phone_number__icontains=search)
        ).distinct()

    # =========================
    # BATCH FILTER
    # =========================
    if selected_batch_id:

        pending_students = pending_students.filter(
            batch_id=selected_batch_id
        )

        all_students = all_students.filter(
            batch_students__batch_id=selected_batch_id
        ).distinct()

    # =========================
    # STUDENT BATCH MAP
    # =========================
    student_batch_rows = BatchStudent.objects.filter(
        batch__is_approved=True
    ).select_related(
        "batch",
        "batch__course",
        "batch__course__course_type",
        "student"
    )

    # =========================
    # TEACHER SECURITY
    # =========================
    if request.user.role == "teacher":

        teacher = get_object_or_404(
            TeacherProfile,
            user=request.user
        )

        student_batch_rows = student_batch_rows.filter(
            batch__assigned_teacher=teacher
        )

    student_batch_map = {}

    for row in student_batch_rows:

        student_batch_map.setdefault(
            row.student_id,
            []
        ).append(row)

    all_students = all_students.order_by("-id")
    
    # =========================
    # PAGINATION
    # =========================
    page = request.GET.get("page", 1)

    paginator = Paginator(all_students, 20)

    all_students = paginator.get_page(page)

    # =========================
    # AJAX REQUEST
    # =========================
    if request.headers.get("x-requested-with") == "XMLHttpRequest":

        html = render_to_string(
            "core/partials/student_rows.html",
            {
                "all_students": all_students,
                "student_batch_map": student_batch_map,
                "request": request
            }
        )

        return JsonResponse({
            "html": html,
            "has_next": all_students.has_next()
        })

    return render(
        request,
        "core/admin_student_approvals.html",
        {

            "pending_students": pending_students,

            "all_students": all_students,

            "approved_batches": approved_batches,

            "student_batch_map": student_batch_map,

            "search": search,

            "selected_batch_id": selected_batch_id,

            "has_student_profile": StudentProfile.objects.filter(
                user=request.user
            ).exists(),
        }
    )

@login_required
def centre_management(request):

    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    if request.method == "POST":

        form = CentreForm(request.POST)

        if form.is_valid():
            form.save()

            messages.success(request, "Centre created successfully.")
            return redirect("centre_management")

        messages.error(request, "Please correct the errors below.")

    else:
        form = CentreForm()

    centres = Centre.objects.all().order_by("-created_at")

    return render(
        request,
        "core/centre_management.html",
        {
            "form": form,
            "centres": centres,
        }
    )
@login_required
def toggle_centre_status(request, centre_id):

    if request.user.role != "admin":
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    centre = get_object_or_404(
        Centre,
        id=centre_id
    )

    centre.is_active = not centre.is_active
    centre.save()

    messages.success(
        request,
        f"{centre.centre_name} status updated successfully."
    )

    return redirect("centre_management")
@login_required
def archive_batch(request, batch_id):
    if request.user.role not in ["admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    if request.user.role == "admin":
        batch = get_object_or_404(
            Batch,
            id=batch_id,
            is_approved=True
        )

    else:
        teacher = get_object_or_404(TeacherProfile, user=request.user)

        batch = get_object_or_404(
            Batch,
            id=batch_id,
            assigned_teacher=teacher,
            is_approved=True
        )

    if request.method == "POST":
        batch.is_closed = True
        batch.ended_at = timezone.now()
        batch.save()

        messages.success(request, "Batch archived successfully.")
        return redirect("admin_approved_batches")

    return redirect("admin_approved_batches")

@login_required
def archived_batches(request):

    if request.user.role not in ["admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    batches_qs = Batch.objects.filter(
        is_approved=True,
        ended_at__isnull=False
    ).select_related(
        "course",
        "course__course_type",
        "assigned_teacher",
        "assigned_teacher__user",
    )

    if request.user.role == "teacher":
        teacher = get_object_or_404(TeacherProfile, user=request.user)
        batches_qs = batches_qs.filter(assigned_teacher=teacher)

    batches_qs = batches_qs.order_by("-ended_at")

    paginator = Paginator(batches_qs, 10)
    page_obj = paginator.get_page(request.GET.get("page", 1))

    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if is_ajax:
        html = render_to_string(
            "core/partials/_archived_batch_cards.html",
            {"batches": page_obj.object_list},
            request=request,
        )
        return JsonResponse({
            "html": html,
            "has_next": page_obj.has_next(),
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
            "total_count": paginator.count,
        })

    return render(request, "core/archived_batches.html", {
        "batches": page_obj.object_list,
        "has_next": page_obj.has_next(),
        "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
        "total_count": paginator.count,
        "has_student_profile": StudentProfile.objects.filter(user=request.user).exists(),
    })

@login_required
def admin_link_student_batch(request, student_id):
    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    student = get_object_or_404(StudentProfile, id=student_id)

    if request.method == "POST":
        batch_id = request.POST.get("batch_id")

        batch = get_object_or_404(
            Batch,
            id=batch_id,
            is_approved=True
        )

        batch_student, created = BatchStudent.objects.get_or_create(
            student=student,
            batch=batch,
            defaults={
                "is_approved": True
            }
        )

        if not created:
            batch_student.is_approved = True
            batch_student.save()
            messages.info(request, "Student is already linked with this batch.")
        else:
            messages.success(request, "Student linked with batch successfully.")

    return redirect("admin_student_approvals")
@login_required
def approve_batch(request, batch_id):
    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    batch = get_object_or_404(Batch, id=batch_id)
    batch.is_approved = True
    batch.save()

    messages.success(request, "Batch approved successfully.")
    return redirect("admin_dashboard")

@login_required
def reject_batch(request, batch_id):
    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    batch = get_object_or_404(Batch, id=batch_id)
    batch.delete()

    messages.success(request, "Batch request rejected successfully.")
    return redirect("admin_dashboard")

@login_required
def approve_student_registration(request, batch_student_id):
    if request.user.role not in ["admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    if request.user.role == "admin":
        batch_student = get_object_or_404(
            BatchStudent, id=batch_student_id,
            is_approved=False, batch__is_approved=True,
        )
        default = "admin_dashboard"
    else:
        teacher = get_object_or_404(TeacherProfile, user=request.user)
        batch_student = get_object_or_404(
            BatchStudent, id=batch_student_id,
            batch__assigned_teacher=teacher,
            batch__is_approved=True, is_approved=False,
        )
        default = "teacher_dashboard"

    batch_student.is_approved = True
    batch_student.save()
    mark_previous_sessions_absent(batch_student)

    messages.success(request, "Student registration approved successfully.")

    return _redirect_after_action(request, default)


@login_required
def reject_student_registration(request, batch_student_id):
    if request.user.role not in ["admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    if request.user.role == "admin":
        batch_student = get_object_or_404(
            BatchStudent, id=batch_student_id,
            is_approved=False, batch__is_approved=True,
        )
        default = "admin_dashboard"
    else:
        teacher = get_object_or_404(TeacherProfile, user=request.user)
        batch_student = get_object_or_404(
            BatchStudent, id=batch_student_id,
            batch__assigned_teacher=teacher,
            batch__is_approved=True, is_approved=False,
        )
        default = "teacher_dashboard"

    batch_student.delete()
    messages.success(request, "Student registration rejected successfully.")

    return _redirect_after_action(request, default)

@login_required
def teacher_dashboard(request):

    if request.user.role != "teacher":
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    teacher = get_object_or_404(
        TeacherProfile,
        user=request.user
    )

    # APPROVED BATCHES
    approved_batches_qs = Batch.objects.filter(
        assigned_teacher=teacher,
        is_approved=True,
        ended_at__isnull=True
    ).select_related(
        "course",
        "course__course_type",
        "assigned_teacher",
        "assigned_teacher__user"
    ).prefetch_related(
        "registration_links"
    ).annotate(
        student_count=Count(
            "batch_students",
            filter=Q(batch_students__is_approved=True)
        )
    ).order_by(
        "-created_at"
    )

    approved_batches_count = approved_batches_qs.count()

    batches = list(approved_batches_qs[:5])

    has_active_links = any(
        batch.registration_links.filter(
            is_active=True
        ).exists()
        for batch in batches
    )

    attach_batch_link_and_qr(
        request,
        batches
    )

    # PENDING BATCHES
    pending_batches = Batch.objects.filter(
        assigned_teacher=teacher,
        is_approved=False
    ).select_related(
        "course",
        "course__course_type",
        "assigned_teacher",
        "assigned_teacher__user"
    ).order_by(
        "-created_at"
    )

    # PENDING STUDENTS
    pending_students = BatchStudent.objects.filter(
        batch__assigned_teacher=teacher,
        batch__is_approved=True,
        is_approved=False
    ).select_related(
        "student",
        "student__user",
        "batch",
        "batch__course",
        "batch__course__course_type"
    ).order_by(
        "-created_at"
    )

    # STUDENT VIEW
    has_student_profile = StudentProfile.objects.filter(
        user=request.user
    ).exists()

    return render(request, "core/teacher_dashboard.html", {

        "teacher": teacher,

        "batches": batches,

        "approved_batches_count": approved_batches_count,

        "pending_batches": pending_batches,

        "pending_students": pending_students,

        "has_student_profile": has_student_profile,

        "has_active_links": has_active_links,

        "vapid_public_key": settings.VAPID_PUBLIC_KEY,

    })

@login_required
def teacher_update_profile(request):
    if request.user.role != "teacher":
        return render(request, "core/unauthorized.html", status=403)

    teacher = get_object_or_404(TeacherProfile, user=request.user)

    if request.method == "POST":
        form = TeacherProfileUpdateForm(request.POST, instance=teacher)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile has been updated.")
            return redirect("teacher_update_profile")
        messages.error(request, "Please correct the errors below.")
    else:
        form = TeacherProfileUpdateForm(instance=teacher)
    
    resend_wait = 0
    sent_at = request.session.get("pw_otp_sent_at")
    if sent_at:
        resend_wait = max(0, int(PW_OTP_RESEND_SECONDS - (time.time() - sent_at)))

    return render(request, "teachers/update_profile.html", {
        "form": form,
        "otp_pending": bool(request.session.get("pw_otp")),
        "otp_just_sent": request.session.pop("pw_otp_just_sent", False),
        "resend_wait": resend_wait,
    })


@login_required
def teacher_send_password_otp(request):
    if request.user.role != "teacher":
        return render(request, "core/unauthorized.html", status=403)
    if request.method != "POST":
        return redirect("teacher_update_profile")

    last = request.session.get("pw_otp_sent_at")
    if last and (time.time() - last) < PW_OTP_RESEND_SECONDS:
        messages.error(request, "Please wait a moment before requesting another code.")
        return redirect("teacher_update_profile")

    otp = get_random_string(6, "0123456789")
    request.session["pw_otp"] = otp
    request.session["pw_otp_sent_at"] = time.time()

    try:
        send_html_email(
            subject="Password Change Verification Code",
            template="emails/otp_login.html",
            context={"otp": otp, "valid_minutes": PW_OTP_VALID_SECONDS // 60},
            recipient=request.user.email,
            fail_silently=False,
        )
        request.session["pw_otp_just_sent"] = True
        messages.success(request, "We've emailed a verification code to your address.")
    except Exception:
        request.session.pop("pw_otp", None)
        request.session.pop("pw_otp_sent_at", None)
        messages.error(request, "Couldn't send the code. Please try again.")

    return redirect("teacher_update_profile")


@login_required
def teacher_change_password(request):
    if request.user.role != "teacher":
        return render(request, "core/unauthorized.html", status=403)
    if request.method != "POST":
        return redirect("teacher_update_profile")

    otp_input        = request.POST.get("otp", "").strip()
    new_password     = request.POST.get("new_password", "")
    confirm_password = request.POST.get("confirm_password", "")

    saved_otp = request.session.get("pw_otp")
    sent_at   = request.session.get("pw_otp_sent_at")

    if not saved_otp or not sent_at:
        messages.error(request, "Please request a verification code first.")
        return redirect("teacher_update_profile")

    if time.time() - sent_at > PW_OTP_VALID_SECONDS:
        request.session.pop("pw_otp", None)
        request.session.pop("pw_otp_sent_at", None)
        messages.error(request, "The verification code expired. Please request a new one.")
        return redirect("teacher_update_profile")

    if otp_input != saved_otp:
        messages.error(request, "Invalid verification code.")
        return redirect("teacher_update_profile")

    if not new_password or not confirm_password:
        messages.error(request, "Both password fields are required.")
        return redirect("teacher_update_profile")

    if new_password != confirm_password:
        messages.error(request, "Passwords do not match.")
        return redirect("teacher_update_profile")

    request.user.set_password(new_password)
    request.user.save()
    update_session_auth_hash(request, request.user)

    request.session.pop("pw_otp", None)
    request.session.pop("pw_otp_sent_at", None)

    messages.success(request, "Password changed successfully.")
    return redirect("teacher_update_profile")

@login_required
def pending_students_partial(request):

    if request.user.role != "teacher":
        return JsonResponse(
            {"success": False},
            status=403
        )

    teacher = get_object_or_404(
        TeacherProfile,
        user=request.user
    )

    pending_students = BatchStudent.objects.filter(
        batch__assigned_teacher=teacher,
        batch__is_approved=True,
        is_approved=False
    ).select_related(
        "student",
        "student__user",
        "batch"
    ).order_by(
        "-created_at"
    )

    html = render_to_string(
        "core/partials/pending_students_rows.html",
        {
            "pending_students": pending_students
        },
        request=request
    )

    return JsonResponse({

        "success": True,

        "count": pending_students.count(),

        "html": html,

    })

@login_required
def live_student_approvals(request):

    if request.user.role != "teacher":
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    teacher = get_object_or_404(
        TeacherProfile,
        user=request.user
    )

    has_active_links = BatchRegistrationLink.objects.filter(
        batch__assigned_teacher=teacher,
        batch__is_approved=True,
        batch__ended_at__isnull=True,
        is_active=True
    ).exists()

    pending_students = BatchStudent.objects.filter(
        batch__assigned_teacher=teacher,
        batch__is_approved=True,
        is_approved=False
    ).select_related(
        "student",
        "student__user",
        "batch"
    ).order_by(
        "-created_at"
    )

    return render(
        request,
        "core/live_student_approvals.html",
        {
            "pending_students": pending_students,
            "has_active_links": has_active_links,
        }
    )

@login_required
def teacher_approved_batches(request):
    if request.user.role != "teacher":
        return render(request, "core/unauthorized.html", status=403)

    teacher = get_object_or_404(TeacherProfile, user=request.user)

    batches = list(
        Batch.objects.filter(
            assigned_teacher=teacher,
            is_approved=True,
            ended_at__isnull=True
        ).select_related(
            "course",
            "course__course_type",
            "assigned_teacher",
            "assigned_teacher__user"
        ).prefetch_related(
            "registration_links"
        ).order_by("-created_at")
    )

    attach_batch_link_and_qr(request, batches)

    return render(request, "core/teacher_approved_batches.html", {
        "teacher": teacher,
        "batches": batches,
        "has_student_profile": StudentProfile.objects.filter(user=request.user).exists(),
    })

@login_required
def student_dashboard(request):

    if request.user.role not in ["student", "admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    student_profile = get_object_or_404(
        StudentProfile.objects.select_related("user"),
        user=request.user
    )

    if not student_profile.is_profile_complete():
        return redirect("complete_profile")

    batch_students = BatchStudent.objects.filter(
        student=student_profile,
        is_approved=True
    ).select_related(
        "batch",
        "batch__course",
        "batch__course__course_type",
        "batch__assigned_teacher",
        "batch__assigned_teacher__user",
        "registration_link"
    ).order_by("-created_at")

    for item in batch_students:
        total_classes = ClassSession.objects.filter(
            batch=item.batch
        ).count()

        present_days = Attendance.objects.filter(
            session__batch=item.batch,
            student=student_profile,
            status="present"
        ).count()

        absent_days = Attendance.objects.filter(
            session__batch=item.batch,
            student=student_profile,
            status="absent"
        ).count()

        item.total_classes = total_classes
        item.present_days = present_days
        item.absent_days = absent_days

        if total_classes > 0:
            item.attendance_percentage = round((present_days / total_classes) * 100, 2)
        else:
            item.attendance_percentage = 0

    return render(request, "core/student_dashboard.html", {
        "student_profile": student_profile,
        "batch_students": batch_students,
    })

def _batch_attendance_context(student_profile, batch, selected_month):
    attendance_qs = Attendance.objects.filter(
        student=student_profile,
        session__batch=batch,
    ).select_related("session").order_by("-session__session_date")

    total_classes = attendance_qs.count()
    present_days  = attendance_qs.filter(status="present").count()
    absent_days   = attendance_qs.filter(status="absent").count()

    attendance_percentage = 0
    if total_classes > 0:
        attendance_percentage = round((present_days / total_classes) * 100, 2)

    available_months = []
    for a in attendance_qs:
        m = a.session.session_date.replace(day=1)
        if m not in available_months:
            available_months.append(m)

    if selected_month:
        year, month = selected_month.split("-")
        attendance_qs = attendance_qs.filter(
            session__session_date__year=year,
            session__session_date__month=month,
        )

    grouped_by_month = {}
    for a in attendance_qs:
        key = a.session.session_date.replace(day=1)
        grouped_by_month.setdefault(key, []).append(a)

    return {
        "batch": batch,
        "student_profile": student_profile,
        "available_months": available_months,
        "selected_month": selected_month,
        "grouped_by_month": grouped_by_month,
        "total_classes": total_classes,
        "present_days": present_days,
        "absent_days": absent_days,
        "attendance_percentage": attendance_percentage,
    }

@login_required
def student_batch_attendance(request, batch_id):
    student_profile = get_object_or_404(StudentProfile.objects.select_related("user"), user=request.user)
    batch = get_object_or_404(Batch.objects.select_related(
        "course", "course__course_type", "assigned_teacher", "assigned_teacher__user"), id=batch_id)
    get_object_or_404(BatchStudent, batch=batch, student=student_profile, is_approved=True)

    ctx = _batch_attendance_context(student_profile, batch, request.GET.get("month"))
    ctx["attendance_filter_url"] = reverse("student_batch_attendance", args=[batch.id])
    return render(request, "core/student_batch_attendance.html", ctx)

@login_required
def batch_student_attendance_admin(request, batch_id, student_id):
    batch = get_object_or_404(Batch.objects.select_related(
        "course", "course__course_type", "assigned_teacher", "assigned_teacher__user"), id=batch_id)

    if not can_manage_batch(request.user, batch):
        return HttpResponseForbidden("You are not allowed to view this attendance.")

    student_profile = get_object_or_404(StudentProfile.objects.select_related("user"), id=student_id)
    get_object_or_404(BatchStudent, batch=batch, student=student_profile)  # must belong to this batch

    ctx = _batch_attendance_context(student_profile, batch, request.GET.get("month"))
    ctx["attendance_filter_url"] = reverse("batch_student_attendance_admin", args=[batch.id, student_profile.id])
    return render(request, "core/student_batch_attendance.html", ctx)

@login_required
def create_class_session(request, batch_id):
    if request.user.role not in ["admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    batch = get_object_or_404(Batch, id=batch_id, is_approved=True)

    if request.user.role == "teacher":
        teacher = get_object_or_404(TeacherProfile, user=request.user)

        if batch.assigned_teacher != teacher:
            return render(request, "core/unauthorized.html", status=403)

    if request.method == "POST":
        # Get session date from the form (should be passed in the POST data)
        date = request.POST.get("date")

        if not date:
            messages.error(request, "Please select session date.")
            return redirect("create_class_session", batch_id=batch.id)

        # Create session, store the current timestamp for creation
        session, created = ClassSession.objects.get_or_create(
            batch=batch,
            session_date=date,  # Use session_date from the form
            defaults={"started_at": timezone.now(), "teacher": teacher}  # Set timestamp for session creation
        )

        # Ensure that attendance for approved students is created automatically for the session
        create_default_absent_attendance_for_session(session)

        if created:
            messages.success(request, "Class session created. All approved students are marked absent by default.")
        else:
            messages.info(request, "Class session already exists. Attendance list is ready.")

        return redirect("take_attendance_session", session_id=session.id)

    return render(request, "core/create_class_session.html", {
        "batch": batch,
        "today": timezone.now().date(),
    })

@login_required
def take_attendance_for_today(request, batch_id):

    if request.user.role not in ["admin", "teacher"]:
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    batch = get_object_or_404(
        Batch,
        id=batch_id,
        is_approved=True
    )

    attendance_user = request.user

    if request.user.role == "teacher":

        teacher_profile = get_object_or_404(
            TeacherProfile,
            user=request.user
        )

        # Teacher can access ONLY assigned batch
        if batch.assigned_teacher != teacher_profile:

            messages.error(
                request,
                "You are not assigned to this batch."
            )

            return render(
                request,
                "core/unauthorized.html",
                status=403
            )

    session_date = timezone.now().date()

    session_time = timezone.localtime().time()

    session, created = ClassSession.objects.get_or_create(
        batch=batch,
        session_date=session_date,
        session_time=session_time,
        defaults={
            "started_at": timezone.now(),
            "teacher": attendance_user
        }
    )

    if created:

        create_default_absent_attendance_for_session(session)

        messages.success(
            request,
            "Attendance session created successfully."
        )

    else:

        messages.info(
            request,
            "Attendance session already exists."
        )
    return redirect(
        "take_attendance_session",
        session_id=session.id
    )

@login_required
def edit_student_profile(request):

    student_profile = StudentProfile.objects.filter(
        user=request.user
    ).first()

    if not student_profile:
        return render(
            request,
            "core/unauthorized.html",
            status=403
        )

    if request.method == "POST":

        # =========================
        # BASIC FIELDS
        # =========================

        full_name = request.POST.get(
            "full_name",
            ""
        ).strip()

        phone_number = request.POST.get(
            "phone_number",
            ""
        ).strip()

        address = request.POST.get(
            "address",
            ""
        ).strip()

        aadhar_no = request.POST.get(
            "aadhar_no",
            ""
        ).strip() or None

        pin_code = request.POST.get(
            "pin_code",
            ""
        ).strip() or None

        year_of_passing = request.POST.get(
            "year_of_passing",
            ""
        ).strip()

        current_password = request.POST.get(
            "current_password",
            ""
        )

        new_password = request.POST.get(
            "new_password",
            ""
        )

        confirm_password = request.POST.get(
            "confirm_password",
            ""
        )

        # =========================
        # PHOTO
        # =========================

        photo = request.FILES.get("photo")

        # =========================
        # VALIDATION
        # =========================

        if not full_name or not phone_number:

            messages.error(
                request,
                "Full name and phone number are required."
            )

            return redirect("edit_student_profile")

        if aadhar_no:

            if not aadhar_no.isdigit() or len(aadhar_no) != 12:

                messages.error(
                    request,
                    "Aadhaar number must be 12 digits."
                )

                return redirect("edit_student_profile")

        if pin_code:

            if not pin_code.isdigit() or len(pin_code) != 6:

                messages.error(
                    request,
                    "PIN code must be 6 digits."
                )

                return redirect("edit_student_profile")

        # =========================
        # UPDATE USER
        # =========================

        request.user.full_name = full_name
        request.user.save()

        # =========================
        # UPDATE STUDENT PROFILE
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

        student_profile.address = address or None

        student_profile.aadhar_no = aadhar_no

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

                return redirect(request.path)
        # =========================
        # SAVE PROFILE
        # =========================

        student_profile.save()

        # =========================
        # PASSWORD UPDATE
        # =========================

        if current_password or new_password or confirm_password:

            if not current_password:

                messages.error(
                    request,
                    "Enter current password."
                )

                return redirect("edit_student_profile")

            if not check_password(
                current_password,
                request.user.password
            ):

                messages.error(
                    request,
                    "Current password is incorrect."
                )

                return redirect("edit_student_profile")

            if not new_password or not confirm_password:

                messages.error(
                    request,
                    "New password and confirm password are required."
                )

                return redirect("edit_student_profile")

            if new_password != confirm_password:

                messages.error(
                    request,
                    "New passwords do not match."
                )

                return redirect("edit_student_profile")

            if len(new_password) < 6:

                messages.error(
                    request,
                    "Password must be at least 6 characters."
                )

                return redirect("edit_student_profile")

            request.user.set_password(new_password)
            request.user.save()

            messages.success(
                request,
                "Profile and password updated successfully. Please login again."
            )

            return redirect("/signout/")

        messages.success(
            request,
            "Profile updated successfully."
        )

        return redirect("student_dashboard")    

    return render(request, "core/edit_student_profile.html", {

        "student_profile": student_profile,
        "edit_user": request.user,
        "is_admin_edit": False,

    })

@login_required
def edit_student_profile_admin(request, student_id):

    if request.user.role not in ["admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    student_profile = get_object_or_404(
        StudentProfile.objects.select_related("user"),
        id=student_id
    )

    edit_user = student_profile.user

    next_url = (
        request.GET.get("next")
        or request.POST.get("next")
        or reverse("admin_student_approvals")
    )

    source_batch_id = (
        request.GET.get("source_batch_id")
        or request.POST.get("source_batch_id")
    )

    if source_batch_id in ["", "None", None]:
        source_batch_id = None

    back_text = "Back"

    # =========================
    # TEACHER ACCESS CHECK
    # =========================

    if request.user.role == "teacher":

        if not source_batch_id:
            return render(request, "core/unauthorized.html", status=403)

        teacher = get_object_or_404(
            TeacherProfile,
            user=request.user
        )

        get_object_or_404(
            BatchStudent,
            batch_id=source_batch_id,
            student=student_profile,
            batch__assigned_teacher=teacher,
            batch__is_approved=True
        )

    # =========================
    # ENROLLED BATCHES
    # =========================

    enrolled_batches = BatchStudent.objects.filter(
        student=student_profile
    ).select_related(
        "batch",
        "batch__course",
        "batch__course__course_type",
        "batch__assigned_teacher",
        "batch__assigned_teacher__user",
    )

    if request.user.role == "teacher" and source_batch_id is not None:
        if source_batch_id is not None:
            enrolled_batches = enrolled_batches.filter(
                batch_id=source_batch_id
            )

    # =========================
    # POST REQUEST
    # =========================

    if request.method == "POST":
        delete_document = request.POST.get("delete_document")

        if delete_document:

            if request.user.role not in ["admin", "teacher"]:
                return render(request, "core/unauthorized.html", status=403)

            deletable_docs = {"photo", "signature", "aadhar_card", "apaar_card", "latest_marksheet", "caste_certificate"}

            if delete_document in deletable_docs:

                file_field = getattr(student_profile, delete_document)

                if file_field:
                    file_field.delete(save=True)   # removes file from storage + clears the field

                messages.success(
                    request,
                    f"{delete_document.replace('_', ' ').title()} deleted. "
                    "The student can now upload a new one."
                )

            else:
                messages.error(request, "Invalid document.")

            return redirect(
                f"{request.path}?next={next_url}&source_batch_id={source_batch_id or ''}"
            )
        
        full_name = request.POST.get(
            "full_name",
            ""
        ).strip()

        phone_number = request.POST.get(
            "phone_number",
            ""
        ).strip()

        aadhar_no = request.POST.get(
            "aadhar_no",
            ""
        ).strip() or None

        pin_code = request.POST.get(
            "pin_code",
            ""
        ).strip() or None

        year_of_passing = request.POST.get(
            "year_of_passing",
            ""
        ).strip()

        # =========================
        # PHOTO
        # =========================

        photo = request.FILES.get("photo")

        # =========================
        # VALIDATIONS
        # =========================

        if not full_name or not phone_number:

            messages.error(
                request,
                "Full name and phone number are required."
            )

            return redirect(
                f"{request.path}?next={next_url}&source_batch_id={source_batch_id or ''}"
            )

        if aadhar_no:

            if not aadhar_no.isdigit() or len(aadhar_no) != 12:

                messages.error(
                    request,
                    "Aadhaar number must be 12 digits."
                )

                return redirect(
                    f"{request.path}?next={next_url}&source_batch_id={source_batch_id or ''}"
                )

        if pin_code:

            if not pin_code.isdigit() or len(pin_code) != 6:

                messages.error(
                    request,
                    "PIN code must be 6 digits."
                )

                return redirect(
                    f"{request.path}?next={next_url}&source_batch_id={source_batch_id or ''}"
                )

        # =========================
        # UPDATE USER MODEL
        # =========================

        edit_user.full_name = full_name

        if edit_user.role not in ["admin", "teacher"]:
            edit_user.role = "student"

        edit_user.save()

        # =========================
        # UPDATE STUDENT PROFILE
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

        student_profile.address = request.POST.get(
            "address",
            ""
        ).strip() or None

    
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

                return redirect(request.path)
        student_profile.save()

        messages.success(
            request,
            "Profile updated successfully."
        )

        return redirect(next_url)

    # =========================
    # RENDER PAGE
    # =========================
    return render(request, "core/edit_student_profile.html", {

        "student_profile": student_profile,
        "edit_user": edit_user,
        "is_admin_edit": True,
        "batch_id": source_batch_id,
        "source_batch_id": source_batch_id,
        "enrolled_batches": enrolled_batches,
        "next_url": next_url,
        "back_text": back_text,
        "can_delete_docs": request.user.role in ["admin", "teacher"],

    })
    
@login_required
def toggle_batch_student_status(request, batch_student_id):

    batch_student = get_object_or_404(
        BatchStudent,
        id=batch_student_id
    )

    if batch_student.status.lower() == "active":
        batch_student.status = "inactive"
    else:
        batch_student.status = "active"

    batch_student.save(update_fields=["status"])

    messages.success(
        request,
        f"Student status changed to {batch_student.status.title()}"
    )

    return redirect(request.GET.get("next", "batches:students_list"))
    
@login_required
def remove_student_from_batch_admin(request, student_id, batch_student_id):
    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    next_url = request.POST.get("next") or reverse("admin_student_approvals")

    batch_student = get_object_or_404(
        BatchStudent,
        id=batch_student_id,
        student_id=student_id
    )

    if request.method == "POST":
        batch_student.delete()
        messages.success(request, "Student removed from batch successfully.")

    return redirect(next_url)
       
@login_required
def batch_sessions(request, batch_id):
    if request.user.role not in ["admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    batch = get_object_or_404(Batch, id=batch_id, is_approved=True)

    if request.user.role == "teacher":
        teacher = get_object_or_404(TeacherProfile, user=request.user)

        if batch.assigned_teacher != teacher:
            return render(request, "core/unauthorized.html", status=403)

    sessions = ClassSession.objects.filter(
        batch=batch
    ).order_by("-session_date", "-session_time")

    today_sessions_count = sessions.filter(
        session_date=timezone.localdate()
    ).count()

    return render(request, "core/batch_sessions.html", {
        "batch": batch,
        "sessions": sessions,
        "today_sessions_count": today_sessions_count,
    })

@login_required
def take_attendance_session(request, session_id):

    if request.user.role not in ["admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    session = get_object_or_404(
        ClassSession.objects.select_related(
            "batch",
            "batch__course",
            "batch__course__course_type",
            "batch__assigned_teacher",
            "batch__assigned_teacher__user",
        ),
        id=session_id
    )

    batch = session.batch

    if request.user.role == "teacher":

        teacher = get_object_or_404(
            TeacherProfile,
            user=request.user
        )

        if batch.assigned_teacher != teacher:
            return render(
                request,
                "core/unauthorized.html",
                status=403
            )

    approved_batch_students = BatchStudent.objects.filter(
        batch=batch,
        is_approved=True
    ).select_related(
        "student",
        "student__user"
    ).order_by("status","student__user__full_name")

    # Default: create absent attendance if not already created
    for batch_student in approved_batch_students:

        Attendance.objects.get_or_create(
            session=session,
            student=batch_student.student,
            defaults={
                "status": "absent"
            }
        )

    # Save submitted attendance
    if request.method == "POST":

        for batch_student in approved_batch_students:

            student = batch_student.student

            status = request.POST.get(
                f"status_{student.id}",
                "absent"
            )

            if status not in ["present", "absent"]:
                status = "absent"

            Attendance.objects.update_or_create(
                session=session,
                student=student,
                defaults={
                    "status": status,
                    "marked_by": request.user,
                }
            )

        messages.success(
            request,
            "Attendance saved successfully."
        )

        return redirect(
            "batch_sessions",
            batch_id=batch.id
        )

    # Read saved attendance status
    attendance_map = {
        attendance.student_id: attendance.status
        for attendance in Attendance.objects.filter(
            session=session
        )
    }

    attendance_rows = []

    for batch_student in approved_batch_students:

        student = batch_student.student
        student_status = batch_student.status.lower()

        attendance_rows.append({
            "student": student,
            "student_status": student_status,
            "status": attendance_map.get(
                student.id,
                "absent"
            )
        })

    has_inactive_students = any(
        row["student_status"] == "inactive"
        for row in attendance_rows
    )

    return render(
        request,
        "core/take_attendance.html",
        {
            "session": session,
            "batch": batch,
            "attendance_rows": attendance_rows,
            "has_inactive_students": has_inactive_students,  
        }
    )

@login_required
def delete_class_session(request, session_id):
    if request.user.role not in ["admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    session = get_object_or_404(
        ClassSession.objects.select_related(
            "batch",
            "batch__assigned_teacher"
        ),
        id=session_id
    )

    if request.user.role == "teacher":
        teacher = get_object_or_404(
            TeacherProfile,
            user=request.user
        )

        if session.batch.assigned_teacher != teacher:
            return render(request, "core/unauthorized.html", status=403)

    batch_id = session.batch.id

    session.delete()

    messages.success(request, "Class session deleted successfully.")

    return redirect("batch_sessions", batch_id=batch_id)

@login_required
def admin_teachers(request):
    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    teachers_qs = TeacherProfile.objects.select_related("user").prefetch_related(
        "batches", "batches__course", "batches__course__course_type"
    ).order_by("user__full_name")
    
    q = request.GET.get("q", "").strip()
    if q:
        teachers_qs = teachers_qs.filter(
            Q(user__full_name__icontains=q)
            | Q(user__email__icontains=q)
            | Q(employee_id__icontains=q)
            | Q(department__icontains=q)
        )

    total_teachers = teachers_qs.count
    paginator = Paginator(teachers_qs, 10)
    page_obj = paginator.get_page(request.GET.get("page", 1))

    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if is_ajax:
        html = render_to_string(
            "core/partials/_teacher_cards.html",
            {"teachers": page_obj.object_list},
            request=request,
        )
        return JsonResponse({
            "html": html,
            "has_next": page_obj.has_next(),
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
            "total_count": paginator.count,
        })

    return render(request, "core/admin_teachers.html", {
        "teachers": page_obj.object_list,
        "total_teachers": total_teachers,
        "has_next": page_obj.has_next(),
        "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
        "total_count": paginator.count,
        "query": q,
    })


@login_required
def statistics_dashboard(request):

    total_students = StudentProfile.objects.count()

    # Gender Statistics

    male_count = StudentProfile.objects.filter(
        gender__iexact="Male"
    ).count()

    female_count = StudentProfile.objects.filter(
        gender__iexact="Female"
    ).count()

    other_count = (
        total_students
        - male_count
        - female_count
    )

    # Category Statistics

    ur_obc_count = StudentProfile.objects.filter(
        category__in=["General", "OBC"]
    ).count()

    sc_count = StudentProfile.objects.filter(
        category="SC"
    ).count()

    st_count = StudentProfile.objects.filter(
        category="ST"
    ).count()

    # Institute Statistics

    institute_stats = (
        StudentProfile.objects
        .exclude(institute_name__isnull=True)
        .exclude(institute_name="")
        .values("institute_name")
        .annotate(total=Count("id"))
        .order_by("-total")
    )

    # Course Statistics

    course_stats = (
        BatchStudent.objects
        .values("batch__course__name")
        .annotate(total=Count("student"))
        .order_by("-total")
    )

    # Batch Statistics

    batch_stats = (
        BatchStudent.objects
        .values("batch__name")
        .annotate(total=Count("student"))
        .order_by("-total")
    )

    # Course Type Statistics

    course_type_stats = (
        BatchStudent.objects
        .values("batch__course__course_type__name")
        .annotate(total=Count("student"))
        .order_by("-total")
    )

    institute_labels = []
    institute_counts = []

    for row in institute_stats:
        institute_labels.append(
            row["institute_name"]
        )
        institute_counts.append(
            row["total"]
        )

    course_labels = []
    course_counts = []

    for row in course_stats:
        if row["batch__course__name"]:
            course_labels.append(
                row["batch__course__name"]
            )
            course_counts.append(
                row["total"]
            )

    batch_labels = []
    batch_counts = []

    for row in batch_stats:
        if row["batch__name"]:
            batch_labels.append(
                row["batch__name"]
            )
            batch_counts.append(
                row["total"]
            )

    course_type_labels = []
    course_type_counts = []

    for row in course_type_stats:
        if row["batch__course__course_type__name"]:
            course_type_labels.append(
                row["batch__course__course_type__name"]
            )
            course_type_counts.append(
                row["total"]
            )

    context = {

        "total_students": total_students,

        # Gender Statistics
        "male_count": male_count,
        "female_count": female_count,
        "other_count": other_count,

        # Category Statistics
        "ur_obc_count": ur_obc_count,
        "sc_count": sc_count,
        "st_count": st_count,

        # Institute Statistics
        "institute_labels": institute_labels,
        "institute_counts": institute_counts,

        # Course Statistics
        "course_labels": course_labels,
        "course_counts": course_counts,

        # Batch Statistics
        "batch_labels": batch_labels,
        "batch_counts": batch_counts,

        # Course Type Statistics
        "course_type_labels": course_type_labels,
        "course_type_counts": course_type_counts,
    }

    return render(
        request,
        "core/statistics_dashboard.html",
        context
    )   
@login_required
def admin_teacher_detail(request, teacher_id):
    if request.user.role != "admin":
        return render(request, "core/unauthorized.html", status=403)

    teacher = get_object_or_404(TeacherProfile, id=teacher_id)

    assigned_batches = Batch.objects.filter(assigned_teacher=teacher)

    pending_batches = Batch.objects.filter(
        assigned_teacher=teacher,
        is_approved=False
    ) if hasattr(Batch, "is_approved") else Batch.objects.none()

    if request.method == "POST":
        form = TeacherProfileUpdateForm(request.POST, instance=teacher, can_edit_email=True)

        if form.is_valid():
            form.save()
            messages.success(request, "Teacher profile updated successfully.")
            return redirect("admin_teacher_detail", teacher_id=teacher.id)
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = TeacherProfileUpdateForm(instance=teacher, can_edit_email=True)
        
    return render(request, "core/admin_teacher_detail.html", {
        "teacher": teacher,
        "form": form,
        "assigned_batches": assigned_batches,
        "pending_batches": pending_batches,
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
    ).order_by("student__user__id")

    # NEW — optionally narrow to specific students
    raw_ids = request.GET.get("student_ids", "").strip()
    if raw_ids:
        id_list = [int(x) for x in raw_ids.split(",") if x.strip().isdigit()]
        if id_list:
            batch_students = batch_students.filter(student__id__in=id_list)

    back_url = request.GET.get("next") or reverse("batch_student_list", args=[batch.id])

    return render(request, "core/print_admission_form_pdf.html", {
        "batch": batch,
        "batch_students": batch_students,
        "back_url": back_url,
    })
     
def unauthorized(request):
    return render(request, "core/unauthorized.html", status=403)


@login_required
def edit_attendance_session(request, session_id):

    session = get_object_or_404(
        ClassSession.objects.select_related(
            "batch"
        ),
        id=session_id
    )

    batch = session.batch

    if request.user.role == "teacher":

        teacher = get_object_or_404(
            TeacherProfile,
            user=request.user
        )

        if batch.assigned_teacher != teacher:

            return render(
                request,
                "core/unauthorized.html",
                status=403
            )

    if request.method == "POST":

        form = AttendanceSessionEditForm(
            request.POST,
            instance=session
        )

        if form.is_valid():

            form.save()

            messages.success(
                request,
                "Session updated successfully."
            )

            return redirect(
                "take_attendance_session",
                session_id=session.id
            )

    else:

        form = AttendanceSessionEditForm(
            instance=session
        )

    return render(
        request,
        "core/edit_attendance_session.html",
        {
            "session": session,
            "form": form,
        }
    )


@login_required
@require_POST
def save_subscription(request):
    data = json.loads(request.body)
    keys = data.get("keys", {})
    PushSubscription.objects.update_or_create(
        endpoint=data["endpoint"],
        defaults={
            "user": request.user,
            "p256dh": keys.get("p256dh", ""),
            "auth": keys.get("auth", ""),
        },
    )
    return JsonResponse({"ok": True})


from .forms import ComposeEmailForm
from .utils.email import send_custom_email

def _compose_email(request, recipients, heading, recipients_display):
    next_url = request.GET.get("next") or request.POST.get("next") or "/"

    if request.method == "POST":
        form = ComposeEmailForm(request.POST)
        if form.is_valid():
            sent = send_custom_email(
                subject=form.cleaned_data["subject"],
                body=form.cleaned_data["body"],
                recipients=recipients,
            )
            if sent:
                messages.success(request, "Email sent successfully.")
            else:
                messages.error(request, "No valid recipients — nothing was sent.")
            return redirect(next_url)
    else:
        form = ComposeEmailForm()

    return render(request, "core/compose_email.html", {
        "form": form,
        "heading": heading,
        "recipients_display": recipients_display,
        "next_url": next_url,
    })


@login_required
def compose_email_student(request, student_id):
    if request.user.role not in ["admin", "teacher"]:
        return render(request, "core/unauthorized.html", status=403)

    student = get_object_or_404(StudentProfile, id=student_id)
    recipients = [student.user.email]

    next_url = request.GET.get("next") or request.POST.get("next") or "/"

    if request.method == "POST":
        form = ComposeEmailForm(request.POST, request.FILES)
        if form.is_valid():
            sent = send_custom_email(
                subject=form.cleaned_data["subject"],
                body=form.cleaned_data["body"],
                recipients=recipients,
                attachments=form.cleaned_data.get("attachments"),
            )
            if sent:
                messages.success(request, "Email sent successfully.")
            else:
                messages.error(request, "No valid recipients — nothing was sent.")
            return redirect(next_url)
    else:
        form = ComposeEmailForm()

    return render(request, "core/compose_email.html", {
        "form": form,
        "heading": f"Email {student.user.full_name}",
        "recipients_display": student.user.email,
        "next_url": next_url,
    })


def offline(request):
    return render(request, "offline.html")


@login_required
def view_student_profile(request, student_id):
    student_profile = get_object_or_404(
        StudentProfile.objects.select_related("user"),
        id=student_id,
    )

    approval = None
    approval_id = request.GET.get("approval")
    if approval_id:
        approval = (
            BatchStudent.objects
            .select_related("batch", "batch__assigned_teacher", "batch__assigned_teacher__user")
            .filter(id=approval_id, is_approved=False)
            .first()
        )
        if approval and (approval.student_id != student_profile.id
                         or not can_manage_batch(request.user, approval.batch)):
            approval = None

    return render(request, "core/edit_student_profile.html", {
        "student_profile": student_profile,
        "edit_user": student_profile.user,
        "view_only": True,
        "can_delete_docs": False,
        "review_approval": approval,
        "next_url": request.GET.get("next", ""),
    })


def _redirect_after_action(request, default):
    next_url = request.POST.get("next") or request.GET.get("next")
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}
    ):
        return redirect(next_url)
    return redirect(default)

from datetime import date   # make sure this import exists

def get_public_batches(request):
    today = timezone.localdate()

    batches = (
        Batch.objects
        .filter(is_approved=True, ended_at__isnull=True)
        .filter(Q(end_date__isnull=True) | Q(end_date__gte=today))
        .select_related("course", "course__course_type", "centre")
        .prefetch_related("registration_links")
        .annotate(
            student_count=Count(
                "batch_students",
                filter=Q(batch_students__is_approved=True),
            )
        )
        .order_by("start_date")
    )

    ongoing, upcoming = [], []

    for batch in batches:
        links = list(batch.registration_links.all())
        active_link = next((l for l in links if l.is_active), None)

        batch.is_registration_open = active_link is not None
        batch.register_url = (
            reverse("student_email_otp_entry", args=[active_link.token])
            if active_link else None
        )

        if active_link:
            batch.reg_status = "open"
        elif links:
            batch.reg_status = "closed"
        else:
            batch.reg_status = "not_opened"

        if batch.start_date and batch.start_date <= today:
            ongoing.append(batch)
        else:
            upcoming.append(batch)
            
    ongoing.sort(key=lambda b: (0 if b.is_registration_open else 1, b.start_date or date.max))
    upcoming.sort(key=lambda b: (0 if b.is_registration_open else 1, b.start_date or date.max))

    return {"ongoing_batches": ongoing, "upcoming_batches": upcoming}
>>>>>>> origin/main
