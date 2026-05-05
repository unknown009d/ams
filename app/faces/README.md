# Face Recognition

A self-contained Django app for student face enrollment and group-photo
recognition. Built for your Django + MySQL + Node/DaisyUI + Docker stack.

## What it does

- **Save face**: A 4-step wizard that captures three angle photos
  (front, left, right) per student and stores a 128-d face encoding for each.
- **Recognize**: Captures a single shot OR a 4-frame burst, detects every
  face in the frame, matches each against the stored gallery, and draws
  labelled boxes over the result.
- **Burst-shot logic on the server**: When multiple frames are sent, faces
  are merged across frames by spatial overlap (IoU) — so a student that
  motion-blurred out of one frame still gets caught if any other frame
  picked them up.
- **Mobile-first DaisyUI UI** with camera flip, pose guide overlay, and
  responsive layout.

---

## Layout

```
faces/
├── apps.py
├── models.py             # Student, FaceEncoding, RecognitionLog
├── admin.py              # Full Django admin integration
├── views.py              # Pages + JSON API
├── urls.py
├── services/             # ← framework-agnostic core lives here
│   ├── face_service.py   # detection, encoding, matching, burst dedup
│   ├── enrollment.py     # save_angle, enroll_student
│   └── recognition.py    # recognize_in_image, recognize_in_burst
├── templates/faces/
│   ├── base.html
│   ├── dashboard.html
│   ├── save.html
│   ├── recognize.html
│   └── students.html
└── static/faces/js/
    ├── face_save.js
    └── face_recognize.js
```

The `services` layer never imports views or templates, so you can call
`enroll_student(...)` from a management command, a Celery task, or
another Django app — the UI is just one consumer.

---

## Installation

### 1. Drop the app into your project

Copy the entire `faces/` directory into your Django project root
(next to `manage.py`).

### 2. Install Python dependencies

Add the contents of `requirements-faces.txt` to your project's
`requirements.txt`, then:

```bash
pip install -r requirements.txt
```

### 3. Update your Dockerfile

`face_recognition` needs `dlib`, which compiles C++. Add the system
packages from `docker-setup.md` to your Django container's Dockerfile
BEFORE the `pip install` step. First build takes 5–10 minutes (dlib
compiles from source). Subsequent builds are cached.

### 4. Wire it into Django settings

```python
# yourproject/settings.py

INSTALLED_APPS = [
    # ...
    "faces",
]

# Required for face image uploads & recognition logs
import os
MEDIA_URL = "/media/"
MEDIA_ROOT = os.path.join(BASE_DIR, "media")

# Optional — increase if you start sending huge burst payloads
DATA_UPLOAD_MAX_MEMORY_SIZE = 25 * 1024 * 1024  # 25 MB
```

### 5. URLs

```python
# yourproject/urls.py
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("faces/", include("faces.urls")),
    # ... your own routes
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
```

### 6. Migrate

```bash
python manage.py makemigrations faces
python manage.py migrate
```

### 7. Visit

- `http://localhost:8000/faces/` — dashboard
- `http://localhost:8000/faces/save/` — enrollment
- `http://localhost:8000/faces/recognize/` — recognition
- `http://localhost:8000/admin/` — manage students & view logs

> **HTTPS reminder**: `getUserMedia()` only works on `https://` or
> `http://localhost`. For LAN testing on a phone, expose your dev server
> through `ngrok`, `mkcert + Caddy`, or run on `localhost` via
> `adb reverse` (Android Chrome).

---

## Integrating with your existing UI

### Use your own base template

Open `faces/templates/faces/base.html`. The current file is self-contained —
it loads Tailwind + DaisyUI from a CDN. Once you've wired DaisyUI through
your Node build, change line 14 to extend your project base:

```django
{% extends "your_base.html" %}
```

…and override the `content`, `title`, and `extra_js` blocks. Your existing
DaisyUI theme will take over automatically since the markup uses semantic
classes (`btn-primary`, `bg-base-100`, `text-base-content` etc.).

### Linking your own User model

`Student` has an `external_ref` CharField that's intentionally untyped —
store a username, UUID, or external system ID there. Or, if you want a
hard ForeignKey, swap it for one in `faces/models.py` and re-migrate.

### Calling the services from your code

```python
from faces.services import enroll_student, recognize_in_burst

# Enrolling from a custom view, signal, or admin action
result = enroll_student(
    name="Aarav Sharma",
    student_code="CSE-2024-014",
    class_name="CSE 3A",
    front_image=front_b64,
    left_image=left_b64,
    right_image=right_b64,
)
if result.success:
    print("Enrolled", result.student.pk)

# Recognizing from a webhook, REST endpoint, or worker
result = recognize_in_burst([img1_b64, img2_b64, img3_b64])
for face in result.results:
    if face.match:
        print(face.match.student_name, face.match.confidence)
```

---

## Tuning

### Match strictness

The default tolerance is `0.50` (in `face_service.DEFAULT_TOLERANCE`).
Lower = stricter. The library default of `0.60` is more permissive but
gives you more false positives in a classroom of similar-looking students.

Override per call:

```python
recognize_in_image(b64, tolerance=0.45)  # very strict
```

### Detection model

`face_service.DETECTION_MODEL = "hog"` is fast on CPU. Switch to `"cnn"`
if you have a GPU container — accuracy is noticeably better at low
resolution.

### Gallery scale

The current implementation pre-loads all encodings into memory on each
recognition call. That's fine for hundreds of students. For thousands+,
swap `_load_gallery` to keep encodings in-process (cache via `lru_cache`,
invalidate on `post_save`/`post_delete`), or move to `pgvector`/FAISS.

---

## Burst-shot behaviour, in plain words

**Why bursts?** A single phone snapshot regularly misses a face — someone
blinked, looked away, or motion-blurred. The classroom shot you take
two seconds later catches them.

**On the client** (`face_recognize.js`): when "Burst mode" is on, we
capture 4 frames ~180 ms apart, send all of them in one payload.

**On the server** (`face_service.merge_burst_detections`):
1. Run face detection on every frame.
2. Pick the frame with the most faces (ties broken by sharpness)
   as the canvas.
3. Walk the other frames; any face whose bounding box doesn't overlap
   (IoU > 0.4) any face we already kept gets added.
4. Match each kept face against the gallery.

The result is a single annotated image with bounding boxes for every
person captured across the whole burst.

---

## API reference

| Method | URL | Body | Returns |
|--------|-----|------|---------|
| GET    | `/faces/api/students/lookup/?code=X` | – | `{ ok, exists, student? }` |
| POST   | `/faces/api/save/` | `{ name, student_code, class_name?, front, left, right }` | `{ ok, student }` or `{ ok:false, details }` |
| POST   | `/faces/api/recognize/` | `{ image }` *or* `{ images: [...] }` | `{ ok, faces_detected, faces_recognized, faces:[...] }` |

All POSTs require Django's CSRF token via the `X-CSRFToken` header
(the templates do this automatically).

---

## Things you may want to add later

- Throttle `api_recognize` (django-ratelimit) to prevent abuse.
- A "live attendance" mode that polls the recognize API every 2-3 seconds.
- Push the encoding gallery into Redis for instant recognition under load.
- Soft-delete on `Student` if you need an audit trail.
- Confidence threshold per match — currently we return any match within
  `tolerance`, but you may want to mark low-confidence matches as "needs review".
