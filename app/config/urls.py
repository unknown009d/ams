"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from core.views import admin_dashboard, teacher_dashboard, student_dashboard
# for pwa
from django.views.generic import TemplateView
from django.http import FileResponse
import os
from django.conf import settings

# for pwa
def service_worker(request):
    path = os.path.join(settings.BASE_DIR, 'static', 'sw.js')
    return FileResponse(open(path, 'rb'), content_type='application/javascript')

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("allauth.urls")),
    path("batches/", include("batches.urls")),
    path("", include("accounts.urls")),
    path("", include("core.urls")),
    path("", include("teachers.urls")),
    path("", include("students.urls")),
    # for pwa
    path('sw.js', service_worker)
]