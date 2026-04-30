from django.db import models
from batches.models import Batch


class ClassSession(models.Model):
    batch = models.ForeignKey(
        Batch,
        on_delete=models.CASCADE,
        related_name="class_sessions"
    )
    date = models.DateField()

    class Meta:
        unique_together = ("batch", "date")
        ordering = ["-date"]

    def __str__(self):
        return f"{self.batch.name} - {self.date}"