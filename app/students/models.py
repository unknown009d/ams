from django.db import models
from django.conf import settings

class StudentProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='student_profile'
    )
    address = models.TextField(blank=True)
    phone_number = models.CharField(max_length=15)
    aadhar_no = models.CharField(max_length=12, unique=True)
    roll_number = models.CharField(max_length=50, unique=True)

    created_at = models.DateTimeField(auto_now_add=True, null=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.user.full_name