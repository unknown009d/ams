from django.db import models


class Student(models.Model):
    """A person whose face we want to recognize.

    Decoupled from any auth/user model on purpose so this app stays
    drop-in. Link it to your own User model via the optional
    `external_ref` field (store a username, email, UUID, whatever).
    """

    name = models.CharField(max_length=255)
    student_id = models.CharField(max_length=64, unique=True)
    class_name = models.CharField(max_length=128, blank=True, default="")
    external_ref = models.CharField(
        max_length=128,
        blank=True,
        default="",
        help_text="Optional reference to your own User/Profile (id, username, etc.)",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["student_id"])]

    def __str__(self):
        return f"{self.name} ({self.student_id})"

    @property
    def is_enrolled(self):
        """A student is fully enrolled when all 3 angles are saved."""
        return self.encodings.count() >= 3


class FaceEncoding(models.Model):
    """One stored face encoding per angle, per student."""

    ANGLE_FRONT = "front"
    ANGLE_LEFT = "left"
    ANGLE_RIGHT = "right"
    ANGLE_CHOICES = [
        (ANGLE_FRONT, "Front"),
        (ANGLE_LEFT, "Left"),
        (ANGLE_RIGHT, "Right"),
    ]

    student = models.ForeignKey(
        Student, on_delete=models.CASCADE, related_name="encodings"
    )
    angle = models.CharField(max_length=10, choices=ANGLE_CHOICES)
    image = models.ImageField(upload_to="faces/%Y/%m/")
    encoding = models.BinaryField()  # pickled numpy array (128-d vector)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("student", "angle")
        ordering = ["student", "angle"]

    def __str__(self):
        return f"{self.student.name} - {self.angle}"


class RecognitionLog(models.Model):
    """Optional audit log of recognition attempts. Useful for analytics
    and for debugging false positives/negatives."""

    image = models.ImageField(upload_to="recognition_logs/%Y/%m/", blank=True, null=True)
    faces_detected = models.PositiveIntegerField(default=0)
    faces_recognized = models.PositiveIntegerField(default=0)
    students = models.ManyToManyField(Student, blank=True, related_name="recognitions")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
