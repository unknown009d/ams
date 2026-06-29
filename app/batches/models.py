from django.db import models
from django.conf import settings
import uuid
from django.db.models import Max
from teachers.models import TeacherProfile
from students.models import StudentProfile
from courses.models import Course


class Centre(models.Model):
    centre_name = models.CharField(
        max_length=255
    )

    centre_code = models.CharField(
        max_length=50,
        unique=True
    )

    address = models.TextField(
        blank=True,
        null=True
    )

    is_active = models.BooleanField(
        default=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"{self.centre_name} ({self.centre_code})"

class Batch(models.Model):

    centre = models.ForeignKey(
        Centre,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="batches"
    )

    name = models.CharField(
        max_length=150,
        unique=True
    )

    course = models.ForeignKey(
        "courses.Course",
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    assigned_teacher = models.ForeignKey(
        TeacherProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="batches"
    )

    start_date = models.DateField(
        null=True,
        blank=True
    )

    end_date = models.DateField(
        null=True,
        blank=True
    )

    start_time = models.TimeField(
        null=True,
        blank=True
    )

    end_time = models.TimeField(
        null=True,
        blank=True
    )

    is_approved = models.BooleanField(default=False)

    is_closed = models.BooleanField(default=False)

    ended_at = models.DateTimeField(
        null=True,
        blank=True
    )
    whatsapp_link = models.URLField(
        max_length=500,
        blank=True,
        null=True
    )
    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def __str__(self):
        return self.name

class BatchRegistrationLink(models.Model):
    batch = models.ForeignKey(
        Batch,
        on_delete=models.CASCADE,
        related_name="registration_links"
    )

    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    deactivated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.batch.name} - {self.token}"

class BatchStudent(models.Model):

    STATUS_ACTIVE = "active"
    STATUS_INACTIVE = "inactive"

    STATUS_CHOICES = [
        (STATUS_ACTIVE, "active"),
        (STATUS_INACTIVE, "inactive"),
    ]

    batch = models.ForeignKey(
        "batches.Batch",
        on_delete=models.CASCADE,
        related_name="batch_students"
    )

    student = models.ForeignKey(
        "students.StudentProfile",
        on_delete=models.CASCADE,
        related_name="batch_students"
    )

    is_approved = models.BooleanField(
        default=False
    )
    hq_approved = models.BooleanField(
        default=False
    )

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default=STATUS_ACTIVE
    )

    form_number = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    registration_link = models.ForeignKey(
        "batches.BatchRegistrationLink",
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        unique_together = ("batch", "student")

        constraints = [
            models.UniqueConstraint(
                fields=["batch", "form_number"],
                name="unique_form_number_per_batch"
            )
        ]

    def save(self, *args, **kwargs):

        if self.form_number is None:

            last_form_number = BatchStudent.objects.filter(
                batch=self.batch
            ).aggregate(
                max_number=Max("form_number")
            )["max_number"]

            self.form_number = (
                1
                if last_form_number is None
                else last_form_number + 1
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.batch.name} - "
            f"{self.student.user.full_name} - "
            f"Form No: {self.form_number}"
        )