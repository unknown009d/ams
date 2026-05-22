import io
from PIL import Image, ImageOps
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
import os


MAX_UPLOAD_SIZE = 10 * 1024 * 1024   # hard reject above 10 MB
TARGET_SIZE     = 2 * 1024 * 1024   # compress down to ~2 MB
MAX_DIMENSION   = 1600              # px, longest side


def compress_uploaded_photo(uploaded_file):
    """Validate size, then return a compressed (<=~2MB) JPEG file."""
    if uploaded_file.size > MAX_UPLOAD_SIZE:
        raise ValidationError(
            "Image is %.1f MB. Maximum allowed is 10 MB."
            % (uploaded_file.size / (1024 * 1024))
        )

    img = Image.open(uploaded_file)
    img = ImageOps.exif_transpose(img)  # fix rotation from phone cameras

    # Flatten transparency, force RGB for JPEG
    if img.mode in ("RGBA", "LA", "P"):
        background = Image.new("RGB", img.size, (255, 255, 255))
        img = img.convert("RGBA")
        background.paste(img, mask=img.split()[-1])
        img = background
    else:
        img = img.convert("RGB")

    # Shrink oversized dimensions (this alone usually gets you under 2 MB)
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
    new_name = uploaded_file.name.rsplit(".", 1)[0] + ".jpg"

    return InMemoryUploadedFile(
        buffer, "photo", new_name, "image/jpeg",
        buffer.getbuffer().nbytes, None
    )

def process_uploaded_photo(photo, full_name, aadhar_no, old_photo=None):

    allowed_extensions = ["jpg", "jpeg", "png"]

    ext = photo.name.split(".")[-1].lower()

    if ext not in allowed_extensions:
        raise ValidationError(
            "Only JPG, JPEG and PNG files are allowed."
        )

    photo = compress_uploaded_photo(photo)

    # =========================
    # NEW FILE NAME
    # =========================
    clean_name = full_name.lower().split(".")[-1].strip().split()[0]

    last4 = "0000"

    if aadhar_no and len(aadhar_no) >= 4:
        last4 = aadhar_no[-4:]

    base_filename = f"{clean_name}_{last4}"

    new_filename = f"{base_filename}.{ext}"

    upload_dir = "students"

    upload_path = f"{upload_dir}/{new_filename}"

    # =========================
    # DELETE PREVIOUS PHOTO
    # EVEN IF NAME/AADHAAR CHANGED
    # =========================

    if old_photo:

        old_path = old_photo.name

        if default_storage.exists(old_path):
            default_storage.delete(old_path)

        # REMOVE OLD FILES WITH SAME BASE NAME
        old_base = os.path.splitext(
            os.path.basename(old_path)
        )[0]

        for old_ext in allowed_extensions:

            old_file = f"{upload_dir}/{old_base}.{old_ext}"

            if default_storage.exists(old_file):
                default_storage.delete(old_file)

    # =========================
    # DELETE CURRENT SAME-NAME FILES
    # =========================

    for old_ext in allowed_extensions:

        old_file = f"{upload_dir}/{base_filename}.{old_ext}"

        if default_storage.exists(old_file):
            default_storage.delete(old_file)

    # =========================
    # SAVE NEW FILE
    # =========================

    file_content = photo.read()

    saved_path = default_storage.save(
        upload_path,
        ContentFile(file_content)
    )

    return saved_path
    