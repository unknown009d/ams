"""Public service API for the faces app.

Import from here, not from internal modules:

    from faces.services import enroll_student, recognize_in_image
"""

from .face_service import (
    DEFAULT_TOLERANCE,
    DetectedFace,
    Match,
    bytes_to_encoding,
    decode_base64_image,
    detect_faces,
    detect_single_face,
    encoding_to_bytes,
    image_to_bytes,
    match_face,
    merge_burst_detections,
)
from .enrollment import enroll_student, save_angle
from .recognition import recognize_in_image, recognize_in_burst

__all__ = [
    # Low-level helpers
    "DEFAULT_TOLERANCE",
    "DetectedFace",
    "Match",
    "decode_base64_image",
    "image_to_bytes",
    "encoding_to_bytes",
    "bytes_to_encoding",
    "detect_faces",
    "detect_single_face",
    "match_face",
    "merge_burst_detections",
    # High-level orchestration (Django-aware)
    "enroll_student",
    "save_angle",
    "recognize_in_image",
    "recognize_in_burst",
]
