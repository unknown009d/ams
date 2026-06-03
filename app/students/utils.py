import io
import os
from PIL import Image, ImageOps
from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.utils.text import slugify


MAX_UPLOAD_SIZE = 10 * 1024 * 1024   # hard reject above this (safety net)
IMAGE_EXTENSIONS = ("jpg", "jpeg", "png", "webp")

# Per-document settings. Tune target_size if files end up too big/small.
DOCUMENT_CONFIGS = {
    "photo": {
        "upload_dir":    "students",
        "allow_pdf":     False,
        "max_dimension": 1280,
        "target_size":   500 * 1024,            # 500 KB
    },
    "signature": {
        "upload_dir":    "students_signatures",
        "allow_pdf":     False,
        "max_dimension": 1000,
        "target_size":   300 * 1024,            # 300 KB
    },
    "aadhar_card": {
        "upload_dir":    "students_aadhar_cards",
        "allow_pdf":     True,                  # PDFs accepted, stored as-is
        "max_dimension": 1800,                  # higher so card text stays readable
        "target_size":   1024 * 1024,           # 1 MB
    },
    "apaar_card": {
        "upload_dir":    "students_apaar_cards",
        "allow_pdf":     True,
        "max_dimension": 1800,
        "target_size":   1024 * 1024,           # 1 MB
    },
    "latest_marksheet": {
        "upload_dir":    "students_marksheets",
        "allow_pdf":     True,
        "max_dimension": 1800,
        "target_size":   1024 * 1024,
    },
    "caste_certificate": {
        "upload_dir":    "students_caste_certs",
        "allow_pdf":     True,
        "max_dimension": 1800,
        "target_size":   1024 * 1024,
    },
}


def _clean_first_name(full_name):
    if not full_name:
        return "student"
    parts = full_name.lower().split(".")[-1].strip().split()
    return parts[0] if parts else "student"


def _aadhar_suffix(aadhar_no):
    return aadhar_no[-4:] if aadhar_no and len(aadhar_no) >= 4 else "0000"


def _compress_image_to_target(image_file, max_dimension, target_size):
    """Open, EXIF-rotate, downscale, then step quality down until under target."""
    img = Image.open(image_file)
    img = ImageOps.exif_transpose(img)

    if img.mode in ("RGBA", "LA", "P"):
        background = Image.new("RGB", img.size, (255, 255, 255))
        img = img.convert("RGBA")
        background.paste(img, mask=img.split()[-1])
        img = background
    else:
        img = img.convert("RGB")

    img.thumbnail((max_dimension, max_dimension), Image.LANCZOS)

    buffer = io.BytesIO()
    quality = 90
    while quality >= 30:
        buffer.seek(0); buffer.truncate(0)
        img.save(buffer, format="JPEG", quality=quality, optimize=True)
        if buffer.tell() <= target_size:
            break
        quality -= 10

    buffer.seek(0)
    return buffer


def _delete_existing_files(upload_dir, base_filename, possible_extensions, old_file=None):
    """Remove the old file (if given) plus anything in upload_dir matching base_filename.*"""
    if old_file:
        old_path = old_file.name
        if default_storage.exists(old_path):
            default_storage.delete(old_path)

        old_base = os.path.splitext(os.path.basename(old_path))[0]
        for ext in possible_extensions:
            candidate = f"{upload_dir}/{old_base}.{ext}"
            if default_storage.exists(candidate):
                default_storage.delete(candidate)

    for ext in possible_extensions:
        candidate = f"{upload_dir}/{base_filename}.{ext}"
        if default_storage.exists(candidate):
            default_storage.delete(candidate)


def process_uploaded_document(uploaded_file, doc_type, full_name, aadhar_no, old_file=None):
    """
    Validate, compress (if image), rename, and save a student document.

    Naming convention: {firstname}_{last4_aadhar}.{jpg|pdf}
    Returns the saved storage path (string).
    """
    if doc_type not in DOCUMENT_CONFIGS:
        raise ValidationError(f"Unknown document type: {doc_type}")

    config = DOCUMENT_CONFIGS[doc_type]

    # Hard size ceiling — sanity check against truly huge uploads
    if uploaded_file.size > MAX_UPLOAD_SIZE:
        raise ValidationError(
            "File is %.1f MB. Maximum allowed is %d MB."
            % (uploaded_file.size / (1024 * 1024), MAX_UPLOAD_SIZE // (1024 * 1024))
        )

    # Allowed extensions for this doc type
    ext = uploaded_file.name.rsplit(".", 1)[-1].lower() if "." in uploaded_file.name else ""
    allowed = list(IMAGE_EXTENSIONS)
    if config["allow_pdf"]:
        allowed.append("pdf")

    if ext not in allowed:
        raise ValidationError(
            "Only %s files are allowed for this document."
            % ", ".join(e.upper() for e in allowed)
        )

    # Compress images; PDFs pass through unchanged
    if ext == "pdf":
        content = uploaded_file.read()
        final_ext = "pdf"
    else:
        compressed = _compress_image_to_target(
            uploaded_file,
            max_dimension=config["max_dimension"],
            target_size=config["target_size"],
        )
        content = compressed.read()
        final_ext = "jpg"

    # Build filename
    base_filename = f"{_clean_first_name(full_name)}_{_aadhar_suffix(aadhar_no)}"
    upload_path = f"{config['upload_dir']}/{base_filename}.{final_ext}"

    # Clean up old versions
    _delete_existing_files(
        upload_dir=config["upload_dir"],
        base_filename=base_filename,
        possible_extensions=allowed,
        old_file=old_file,
    )

    # Save and return the storage path
    return default_storage.save(upload_path, ContentFile(content))

TARGET_SIZE = 2 * 1024 * 1024 # ~2 MB
MAX_DIMENSION = 1600 # px
def process_uploaded_photo(photo, full_name="", aadhar_no=None, old_photo=None):
    """Validate, compress to <=~2MB JPEG, name it, and remove the old photo."""
    if photo.size > MAX_UPLOAD_SIZE:
        raise ValidationError(
            "Image is %.1f MB. Maximum allowed is 10 MB."
            % (photo.size / (1024 * 1024))
        )

    img = Image.open(photo)
    img = ImageOps.exif_transpose(img)

    # Flatten transparency, force RGB for JPEG
    if img.mode in ("RGBA", "LA", "P"):
        background = Image.new("RGB", img.size, (255, 255, 255))
        img = img.convert("RGBA")
        background.paste(img, mask=img.split()[-1])
        img = background
    else:
        img = img.convert("RGB")

    # Shrink oversized dimensions
    img.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.LANCZOS)

    # Step quality down until under target
    buffer = io.BytesIO()
    quality = 90
    while quality >= 30:
        buffer.seek(0)
        buffer.truncate(0)
        img.save(buffer, format="JPEG", quality=quality, optimize=True)
        if buffer.tell() <= TARGET_SIZE:
            break
        quality -= 10

    buffer.seek(0)

    # Build a meaningful filename from name + aadhaar
    first_name = full_name.split()[0] if full_name.strip() else "student"
    base = slugify(full_name) or "student"
    if aadhar_no:
        base = f"{base}_{aadhar_no[-4:]}"
    new_name = f"{base}.jpg"

    # Remove the previous photo file from storage
    if old_photo:
        old_photo.delete(save=False)

    return InMemoryUploadedFile(
        buffer, "photo", new_name, "image/jpeg",
        buffer.getbuffer().nbytes, None
    )