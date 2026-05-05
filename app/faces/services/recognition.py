"""High-level recognition workflow.

`recognize_in_image` is the simple path: one frame in, results out.
`recognize_in_burst` is the burst-shot path: 3-4 frames in, faces are
merged across frames so a face that one frame missed (motion blur,
half-turned head, blink) still gets caught by another.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Sequence

from django.core.files.base import ContentFile

from ..models import FaceEncoding, RecognitionLog, Student
from . import face_service


@dataclass
class RecognizedFace:
    box: dict
    match: Optional[face_service.Match] = None  # None => unrecognized

    def to_dict(self) -> dict:
        return {
            "box": self.box,
            "recognized": self.match is not None,
            "match": self.match.to_dict() if self.match else None,
        }


@dataclass
class RecognitionResult:
    faces_detected: int
    faces_recognized: int
    results: List[RecognizedFace] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "faces_detected": self.faces_detected,
            "faces_recognized": self.faces_recognized,
            "faces": [r.to_dict() for r in self.results],
        }


# ---------------------------------------------------------------------------
# Gallery loading
# ---------------------------------------------------------------------------


def _load_gallery() -> list:
    """Pre-load all encodings into memory.

    Returns a list of (student_pk, name, student_code, encoding-array).
    For classroom-scale galleries (hundreds of students × 3 angles)
    this is a few MB of numpy at most. If you grow much larger, swap
    this for a vector index (FAISS/pgvector).
    """
    rows = (
        FaceEncoding.objects
        .select_related("student")
        .values_list(
            "student__pk",
            "student__name",
            "student__student_id",
            "encoding",
        )
    )
    gallery = []
    for pk, name, code, blob in rows:
        gallery.append((pk, name, code, face_service.bytes_to_encoding(blob)))
    return gallery


def _dedupe_matches(results: List[RecognizedFace]) -> List[RecognizedFace]:
    """If the same student got matched to multiple faces in the frame,
    keep only the highest-confidence match. Everyone else from that
    student becomes unrecognized — better than confidently mislabelling
    two people as the same student."""
    by_student: dict[int, int] = {}  # student_pk -> index into results
    for idx, r in enumerate(results):
        if r.match is None:
            continue
        prior = by_student.get(r.match.student_id)
        if prior is None or r.match.confidence > results[prior].match.confidence:
            if prior is not None:
                results[prior] = RecognizedFace(box=results[prior].box, match=None)
            by_student[r.match.student_id] = idx
        else:
            results[idx] = RecognizedFace(box=r.box, match=None)
    return results


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def recognize_in_image(
    base64_image: str,
    *,
    tolerance: float = face_service.DEFAULT_TOLERANCE,
    log: bool = True,
) -> RecognitionResult:
    """Recognize every face in a single image."""
    image = face_service.decode_base64_image(base64_image)
    faces = face_service.detect_faces(image)
    return _recognize(image, faces, tolerance=tolerance, log=log)


def recognize_in_burst(
    base64_images: Sequence[str],
    *,
    tolerance: float = face_service.DEFAULT_TOLERANCE,
    log: bool = True,
) -> RecognitionResult:
    """Recognize faces across a 3-4 frame burst.

    Faces are deduped across frames by spatial overlap, so a student
    whose face was missed in one frame (blur/turn/blink) still gets
    picked up if any other frame caught them.
    """
    if not base64_images:
        return RecognitionResult(faces_detected=0, faces_recognized=0)

    decoded = [face_service.decode_base64_image(b) for b in base64_images]
    canvas, faces = face_service.merge_burst_detections(decoded)
    if canvas is None:
        canvas = decoded[0]
    return _recognize(canvas, faces, tolerance=tolerance, log=log)


# ---------------------------------------------------------------------------
# Internal
# ---------------------------------------------------------------------------


def _recognize(image, faces, *, tolerance: float, log: bool) -> RecognitionResult:
    if not faces:
        if log:
            _log_attempt(image, recognized=[], detected_count=0)
        return RecognitionResult(faces_detected=0, faces_recognized=0)

    gallery = _load_gallery()
    results: List[RecognizedFace] = []
    for face in faces:
        match = face_service.match_face(face.encoding, gallery, tolerance=tolerance)
        results.append(RecognizedFace(box=face.box, match=match))

    results = _dedupe_matches(results)
    recognized_pks = [r.match.student_id for r in results if r.match]

    if log:
        _log_attempt(image, recognized=recognized_pks, detected_count=len(faces))

    return RecognitionResult(
        faces_detected=len(faces),
        faces_recognized=len(recognized_pks),
        results=results,
    )


def _log_attempt(image, *, recognized: list, detected_count: int) -> None:
    try:
        entry = RecognitionLog(
            faces_detected=detected_count,
            faces_recognized=len(recognized),
        )
        entry.image.save(
            f"recognition_{entry.pk or 'new'}.jpg",
            ContentFile(face_service.image_to_bytes(image, quality=70)),
            save=False,
        )
        entry.save()
        if recognized:
            entry.students.set(Student.objects.filter(pk__in=recognized))
    except Exception:  # logging must never break recognition
        pass
