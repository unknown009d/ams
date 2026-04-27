from django.db import models
from batches.models import Batch

class ClassSession(models.Model):
    batch = models.ForeignKey(Batch, on_delete=models.CASCADE, related_name='sessions')
    date = models.DateField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['batch', 'date'], name='unique_batch_date')
        ]

    def __str__(self):
        return f"{self.batch.name} - {self.date}"