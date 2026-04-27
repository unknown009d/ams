from django.contrib import admin
from .models import Batch, BatchStudent, BatchRegistrationLink

admin.site.register(Batch)
admin.site.register(BatchStudent)
admin.site.register(BatchRegistrationLink)