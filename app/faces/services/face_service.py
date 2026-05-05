"""
Core face-recognition service.

This module is intentionally framework-agnostic: it does NOT touch Django
models or settings directly. That keeps it reusable in management commands,
async workers, scripts, or any other Python context.

Powered by `face_recognition` (built on dlib). The encodings it produces
are 128-dimensional float64 numpy arrays that we pickle for storage.
"""

from __future__ import annotations

import base64
import io
import pickle
from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence, Tuple

import face_recognition
import numpy as np
from PIL import Image, ImageOps


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class DetectedFace:
    """A single face detected in an image."""

    # (top, right, bottom, left) — face_recognition's native format
    location: Tuple[int, int, int, int]
    encoding: np.ndarray

    @property
    def box(self) -> dict:
        """Return location as a serialisable dict for the frontend."""
        top, right, bottom, left = self.location
        return {
            "top": int(top),
            "right": int(right),
            "bottom": int(bottom),
            "left": int(left),
            "width": int(right - left),
            "height": int(bottom - top),
        }


@dataclass
class Match:
    """Result of comparing one unknown face against a gallery."""

    student_id: int
    student_name: str
    student_code: str
    distance: float
    confidence: float  # 0.0–1.0, higher is better

    def to_dict(self) -> dict:
        return {
            "student_id": self.student_id,
            "name": self.student_name,
            "student_code": self.student_code,
            "distance": round(self.distance, 4),
            "confidence": round(self.confidence, 4),
        }


# ---------------------------------------------------------------------------
# Image helpers
# ---------------------------------------------------------------------------


def decode_base64_image(data_url_or_b64: str) -> np.ndarray:
    """Decode a base64 string (or full data URL) into a numpy RGB array."""
    if "," in data_url_or_b64 and data_url_or_b64.startswith("data:"):
        data_url_or_b64 = data_url_or_b64.split(",", 1)[1]
    raw = base64.b64decode(data_url_or_b64)
    img = Image.open(io.BytesIO(raw))
    # Mobile cameras often embed EXIF rotation; respect it.
    img = ImageOps.exif_transpose(img)
    if img.mode != "RGB":
        img = img.convert("RGB")
    return np.array(img)


def image_to_bytes(image_array: np.ndarray, fmt: str = "JPEG", quality: int = 85) -> bytes:
    """Serialise a numpy image to bytes for storage in an ImageField."""
    img = Image.fromarray(image_array)
    buf = io.BytesIO()
    img.save(buf, format=fmt, quality=quality, optimize=True)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Encoding (pickle <-> numpy)
# ---------------------------------------------------------------------------


def encoding_to_bytes(encoding: np.ndarray) -> bytes:
    return pickle.dumps(np.asarray(encoding, dtype=np.float64))


def bytes_to_encoding(data: bytes) -> np.ndarray:
    return pickle.loads(data)


# ---------------------------------------------------------------------------
# Detection / encoding
# ---------------------------------------------------------------------------


# Detection model: "hog" is fast on CPU, "cnn" is more accurate but needs GPU.
DETECTION_MODEL = "hog"

# Lower tolerance => stricter match. 0.6 is the library default.
# 0.5 is a sensible production default for classroom-sized galleries.
DEFAULT_TOLERANCE = 0.50


def detect_faces(image: np.ndarray, model: str = DETECTION_MODEL) -> List[DetectedFace]:
    """Detect every face in an image and compute its 128-d encoding."""
    locations = face_recognition.face_locations(image, model=model)
    if not locations:
        return []
    encodings = face_recognition.face_encodings(image, known_face_locations=locations)
    return [DetectedFace(location=loc, encoding=enc) for loc, enc in zip(locations, encodings)]


def detect_single_face(image: np.ndarray) -> Optional[DetectedFace]:
    """For face-save: enforce that the frame contains exactly one face."""
    faces = detect_faces(image)
    if len(faces) != 1:
        return None
    return faces[0]


# ---------------------------------------------------------------------------
# Matching
# ---------------------------------------------------------------------------


def _distance_to_confidence(distance: float, threshold: float = DEFAULT_TOLERANCE) -> float:
    """Map a face_distance to a 0–1 confidence score.

    Uses the same monotonic curve the upstream `face_recognition` author
    recommends in the project README. Anything past the threshold gets
    a sub-50% score; very close matches approach 1.0.
    """
    if distance > threshold:
        # Linear ramp from 50% at threshold down to 0% at 1.0.
        linear_val = (1.0 - distance) / ((1.0 - threshold) * 2.0)
        return max(0.0, linear_val)
    # Inside threshold: nonlinear ramp that emphasises tight matches.
    linear_val = 1.0 - (distance / (threshold * 2.0))
    return min(1.0, linear_val + ((1.0 - linear_val) * ((threshold - distance) / threshold) * 0.2))


def match_face(
    unknown_encoding: np.ndarray,
    gallery: Sequence[Tuple[int, str, str, np.ndarray]],
    tolerance: float = DEFAULT_TOLERANCE,
) -> Optional[Match]:
    """Find the closest gallery entry for `unknown_encoding`.

    `gallery` is a sequence of (student_pk, student_name, student_code, encoding).
    A student that has multiple stored angles will appear multiple times in
    the gallery; we keep the best (lowest distance) match per student.
    """
    if not gallery:
        return None

    encodings = np.asarray([row[3] for row in gallery], dtype=np.float64)
    distances = face_recognition.face_distance(encodings, unknown_encoding)

    best_idx = int(np.argmin(distances))
    best_distance = float(distances[best_idx])
    if best_distance > tolerance:
        return None

    pk, name, code, _ = gallery[best_idx]
    return Match(
        student_id=pk,
        student_name=name,
        student_code=code,
        distance=best_distance,
        confidence=_distance_to_confidence(best_distance, tolerance),
    )


# ---------------------------------------------------------------------------
# Burst-shot helpers
# ---------------------------------------------------------------------------


def best_burst_image(images: Iterable[np.ndarray]) -> Optional[Tuple[np.ndarray, List[DetectedFace]]]:
    """Pick the burst frame with the highest face count.

    Used for face-save (we want the clearest single face) and as one of
    the strategies for recognition. Ties broken by image sharpness
    (variance of Laplacian — higher is sharper).
    """
    best: Optional[Tuple[np.ndarray, List[DetectedFace], float]] = None
    for img in images:
        faces = detect_faces(img)
        if not faces:
            continue
        sharpness = _laplacian_variance(img)
        score = (len(faces), sharpness)
        if best is None or score > (len(best[1]), best[2]):
            best = (img, faces, sharpness)
    if best is None:
        return None
    return best[0], best[1]


def merge_burst_detections(
    images: Sequence[np.ndarray],
    iou_threshold: float = 0.4,
) -> Tuple[Optional[np.ndarray], List[DetectedFace]]:
    """Merge detections across a burst, deduping by spatial overlap (IoU).

    Strategy: pick the frame with the highest face count as the "canvas",
    then add faces from other frames whose bounding box does NOT overlap
    any face already kept. This catches faces that one frame missed
    because of motion blur or a partially-turned head.
    """
    if not images:
        return None, []

    scored = []
    for img in images:
        faces = detect_faces(img)
        scored.append((img, faces, _laplacian_variance(img)))
    scored.sort(key=lambda x: (len(x[1]), x[2]), reverse=True)

    canvas_img, kept_faces, _ = scored[0]
    if not kept_faces:
        return canvas_img, []

    for _, faces, _sharpness in scored[1:]:
        for face in faces:
            if not any(_iou(face.location, k.location) > iou_threshold for k in kept_faces):
                kept_faces.append(face)

    return canvas_img, kept_faces


def _iou(a: Tuple[int, int, int, int], b: Tuple[int, int, int, int]) -> float:
    """Intersection-over-union for two (top, right, bottom, left) boxes."""
    a_top, a_right, a_bottom, a_left = a
    b_top, b_right, b_bottom, b_left = b
    inter_top = max(a_top, b_top)
    inter_left = max(a_left, b_left)
    inter_bottom = min(a_bottom, b_bottom)
    inter_right = min(a_right, b_right)
    if inter_bottom <= inter_top or inter_right <= inter_left:
        return 0.0
    inter = (inter_bottom - inter_top) * (inter_right - inter_left)
    area_a = (a_bottom - a_top) * (a_right - a_left)
    area_b = (b_bottom - b_top) * (b_right - b_left)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def _laplacian_variance(image: np.ndarray) -> float:
    """Cheap sharpness metric without importing OpenCV."""
    if image.ndim == 3:
        gray = np.dot(image[..., :3], [0.299, 0.587, 0.114])
    else:
        gray = image
    # Simple 3x3 Laplacian via numpy convolution.
    kernel = np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], dtype=np.float64)
    h, w = gray.shape
    if h < 3 or w < 3:
        return 0.0
    padded = np.pad(gray, 1, mode="edge")
    out = (
        padded[:-2, 1:-1] * kernel[0, 1]
        + padded[2:, 1:-1] * kernel[2, 1]
        + padded[1:-1, :-2] * kernel[1, 0]
        + padded[1:-1, 2:] * kernel[1, 2]
        + padded[1:-1, 1:-1] * kernel[1, 1]
    )
    return float(out.var())
