from django.db import models
from teachers.models import TeacherProfile
from students.models import StudentProfile
import uuid
from django.conf import settings


class Batch(models.Model):
    name = models.CharField(max_length=100, unique=True)
    assigned_teacher = models.ForeignKey(
        TeacherProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='batches'
    )

    def __str__(self):
        return self.name


class BatchRegistrationLink(models.Model):
    batch = models.ForeignKey(
        Batch,
        on_delete=models.CASCADE,
        related_name='registration_links'
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    deactivated_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.batch.name} - {self.token}"


class BatchStudent(models.Model):
    batch = models.ForeignKey(
        Batch,
        on_delete=models.CASCADE,
        related_name='batch_students'
    )
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name='student_batches'
    )
    registration_link = models.ForeignKey(
        BatchRegistrationLink,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='registered_students'
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['batch', 'student'],
                name='unique_batch_student'
            )
        ]

    def __str__(self):
        return f"{self.student} - {self.batch}"