from django.db import models
from django.conf import settings
from django.utils import timezone
from batches.models import Batch

class ClassSession(models.Model):
    batch = models.ForeignKey(
        Batch,
        on_delete=models.CASCADE,
        related_name="class_sessions"
    )

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_sessions",
        null=True,
        blank=True
    )

    session_date = models.DateField(default=timezone.localdate)
    session_time = models.TimeField(default=timezone.localtime)  # Time field for attendance session time
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.batch} | {self.session_date} | {self.session_time}"