from django.db import models
from django.conf import settings


class StudentProfile(models.Model):

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="student_profile"
    )

    full_name = models.CharField(max_length=150, blank=True)
    father_name = models.CharField(max_length=150, blank=True, null=True)
    mother_name = models.CharField(max_length=150, blank=True, null=True)

    dob = models.DateField(blank=True, null=True)
    gender = models.CharField(max_length=20, blank=True, null=True)
    marital_status = models.CharField(max_length=20, blank=True, null=True)
    category = models.CharField(max_length=30, blank=True, null=True)
    religion = models.CharField(max_length=30, blank=True, null=True)

    phone_number = models.CharField(max_length=15, blank=True, null=True)
    aadhar_no = models.CharField(max_length=12, unique=True, blank=True, null=True)
    apaar_id = models.CharField(max_length=50, blank=True, null=True)

    year_of_passing = models.PositiveIntegerField(blank=True, null=True)
    institute_name = models.CharField(
    max_length=255,
    blank=True,
    null=True
    )

    department_name = models.CharField(max_length=255, blank=True, null=True)

    highest_education = models.CharField(
        max_length=150,
        blank=True,
        null=True
    )
    photo = models.ImageField(
        upload_to="students/",
        blank=True,
        null=True
    )

    village = models.CharField(max_length=100, blank=True, null=True)
    post_office = models.CharField(max_length=100, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    district = models.CharField(max_length=100, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    pin_code = models.CharField(max_length=6, blank=True, null=True)
    address = models.TextField(blank=True, null=True)

    signature   = models.ImageField(upload_to="student_signatures/", null=True, blank=True)
    aadhar_card = models.FileField (upload_to="student_documents/aadhar/", null=True, blank=True)
    apaar_card  = models.FileField (upload_to="student_documents/apaar/",  null=True, blank=True)
    latest_marksheet  = models.FileField(upload_to="student_documents/marksheet/", null=True, blank=True)
    caste_certificate = models.FileField(upload_to="student_documents/caste/",     null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Add/remove values here (must match the lowercase values stored in `category`).
    CASTE_CERT_CATEGORIES = {"sc", "st"}

    def requires_caste_certificate(self):
        return (self.category or "").lower() in self.CASTE_CERT_CATEGORIES

    def is_profile_complete(self):
        required = [
            self.photo, self.signature, self.aadhar_card,
            self.apaar_card, self.latest_marksheet,
        ]
        if self.requires_caste_certificate():
            required.append(self.caste_certificate)
        return all(required)

    def __str__(self):
        return f"{self.full_name} ({self.id})"