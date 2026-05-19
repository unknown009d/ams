import io
from PIL import Image, ImageOps
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.core.exceptions import ValidationError

MAX_UPLOAD_SIZE = 10 * 1024 * 1024   # hard reject above 10 MB
TARGET_SIZE     = 2 * 1024 * 1024   # compress down to ~2 MB
MAX_DIMENSION   = 1600              # px, longest side


def process_uploaded_photo(uploaded_file):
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