from __future__ import annotations

import json

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from .models import Student
from .services import enroll_student, recognize_in_burst, recognize_in_image


# ---------------------------------------------------------------------------
# Rendered pages
# ---------------------------------------------------------------------------


def dashboard(request):
    return render(
        request,
        "faces/dashboard.html",
        {
            "total_students": Student.objects.count(),
            "fully_enrolled": sum(1 for s in Student.objects.all() if s.is_enrolled),
            "recent": Student.objects.order_by("-created_at")[:5],
        },
    )


def face_save_page(request):
    return render(request, "faces/save.html")


def face_recognize_page(request):
    return render(request, "faces/recognize.html")


def student_list(request):
    students = Student.objects.prefetch_related("encodings").all()
    q = request.GET.get("q", "").strip()
    if q:
        students = students.filter(name__icontains=q) | students.filter(student_id__icontains=q)
    return render(request, "faces/students.html", {"students": students, "q": q})


@require_POST
def delete_student(request, pk: int):
    student = get_object_or_404(Student, pk=pk)
    student.delete()
    messages.success(request, f"Removed {student.name}.")
    return redirect("faces:students")


# ---------------------------------------------------------------------------
# JSON API
# ---------------------------------------------------------------------------


def _json_body(request) -> dict:
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        return {}


@require_POST
def api_save(request):
    """Save a student with their three angle photos.

    Expected JSON body:
        {
          "name": "...",
          "student_code": "...",
          "class_name": "...",          (optional)
          "external_ref": "...",         (optional)
          "front": "<base64 or data url>",
          "left":  "<base64 or data url>",
          "right": "<base64 or data url>"
        }
    """
    data = _json_body(request)

    required = ["name", "student_code", "front", "left", "right"]
    missing = [f for f in required if not data.get(f)]
    if missing:
        return JsonResponse(
            {"ok": False, "error": f"Missing fields: {', '.join(missing)}"}, status=400
        )

    result = enroll_student(
        name=data["name"].strip(),
        student_code=data["student_code"].strip(),
        class_name=data.get("class_name", "").strip(),
        external_ref=data.get("external_ref", "").strip(),
        front_image=data["front"],
        left_image=data["left"],
        right_image=data["right"],
    )

    if not result.success:
        return JsonResponse(
            {
                "ok": False,
                "error": "Could not enroll student.",
                "details": result.errors,
                "saved_angles": result.saved_angles,
            },
            status=422,
        )

    return JsonResponse(
        {
            "ok": True,
            "student": {
                "id": result.student.pk,
                "name": result.student.name,
                "student_code": result.student.student_id,
                "class_name": result.student.class_name,
            },
        }
    )


@require_POST
def api_recognize(request):
    """Recognize faces in an image (or burst of images).

    Expected JSON body — pick one:
        { "image": "<base64>" }
        { "images": ["<base64>", "<base64>", ...] }   ← burst-shot mode
    """
    data = _json_body(request)
    images = data.get("images")
    if images and isinstance(images, list):
        result = recognize_in_burst(images)
    elif data.get("image"):
        result = recognize_in_image(data["image"])
    else:
        return JsonResponse(
            {"ok": False, "error": "Provide either `image` or `images` in body."},
            status=400,
        )

    return JsonResponse({"ok": True, **result.to_dict()})


@require_GET
def api_lookup_student(request):
    code = request.GET.get("code", "").strip()
    if not code:
        return JsonResponse({"ok": False, "error": "Missing `code`."}, status=400)
    try:
        s = Student.objects.get(student_id=code)
    except Student.DoesNotExist:
        return JsonResponse({"ok": True, "exists": False})
    return JsonResponse(
        {
            "ok": True,
            "exists": True,
            "student": {
                "id": s.pk,
                "name": s.name,
                "student_code": s.student_id,
                "class_name": s.class_name,
                "is_enrolled": s.is_enrolled,
            },
        }
    )
