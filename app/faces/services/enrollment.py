"""High-level enrollment workflow.

These helpers wrap the framework-agnostic functions in `face_service`
with the Django ORM and file storage. Call them from views, management
commands, or any other Django context.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Optional

from django.core.files.base import ContentFile
from django.db import transaction

from ..models import FaceEncoding, Student
from . import face_service


@dataclass
class AngleSaveResult:
    success: bool
    angle: str
    error: Optional[str] = None


@dataclass
class EnrollmentResult:
    success: bool
    student: Optional[Student] = None
    saved_angles: Optional[list] = None
    errors: Optional[dict] = None


def save_angle(student: Student, angle: str, base64_image: str) -> AngleSaveResult:
    """Save a single angle (front | left | right) for an existing student.

    The frame must contain exactly one face — we error out otherwise so
    we never silently store a bad encoding.
    """
    if angle not in {"front", "left", "right"}:
        return AngleSaveResult(False, angle, error=f"Invalid angle: {angle!r}")

    try:
        image = face_service.decode_base64_image(base64_image)
    except Exception as exc:  # noqa: BLE001
        return AngleSaveResult(False, angle, error=f"Could not decode image: {exc}")

    face = face_service.detect_single_face(image)
    if face is None:
        return AngleSaveResult(
            False,
            angle,
            error="Frame must contain exactly one clearly-visible face.",
        )

    image_bytes = face_service.image_to_bytes(image)
    encoding_blob = face_service.encoding_to_bytes(face.encoding)
    filename = f"{student.student_id}_{angle}_{uuid.uuid4().hex[:8]}.jpg"

    # Upsert: replace any existing encoding for this (student, angle).
    FaceEncoding.objects.filter(student=student, angle=angle).delete()
    fe = FaceEncoding(student=student, angle=angle, encoding=encoding_blob)
    fe.image.save(filename, ContentFile(image_bytes), save=False)
    fe.save()

    return AngleSaveResult(True, angle)


@transaction.atomic
def enroll_student(
    *,
    name: str,
    student_code: str,
    class_name: str = "",
    front_image: str,
    left_image: str,
    right_image: str,
    external_ref: str = "",
) -> EnrollmentResult:
    """Create or update a student and store all three angles in one shot.

    Wrapped in a transaction so a failure on any angle rolls back cleanly.
    """
    student, _created = Student.objects.update_or_create(
        student_id=student_code,
        defaults={
            "name": name,
            "class_name": class_name,
            "external_ref": external_ref,
        },
    )

    errors: dict[str, str] = {}
    saved: list[str] = []

    for angle, b64 in (
        ("front", front_image),
        ("left", left_image),
        ("right", right_image),
    ):
        result = save_angle(student, angle, b64)
        if result.success:
            saved.append(angle)
        else:
            errors[angle] = result.error or "Unknown error"

    if errors:
        # Roll back the whole transaction by raising — we don't want
        # partially-enrolled students sitting in the gallery.
        transaction.set_rollback(True)
        return EnrollmentResult(
            success=False,
            student=None,
            saved_angles=saved,
            errors=errors,
        )

    return EnrollmentResult(success=True, student=student, saved_angles=saved)
