from django.db import models
from students.models import StudentProfile
from class_sessions.models import ClassSession


class Attendance(models.Model):
    STATUS_CHOICES = [
        ("present", "Present"),
        ("absent", "Absent"),
    ]

    session = models.ForeignKey(
        ClassSession,
        on_delete=models.CASCADE,
        related_name="attendances"
    )
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="attendances"
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES)

    class Meta:
        unique_together = ("session", "student")

    def __str__(self):
        return f"{self.student.user.full_name} - {self.session} - {self.status}"