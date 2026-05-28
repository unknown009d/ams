from django.conf import settings
from django.shortcuts import redirect
from .models import StudentProfile


class ProfileCompletionMiddleware:
    _BASE_EXEMPT = (
        "/batches/complete-profile/",
        "/batches/internal-media-auth",
        "/accounts/",
        "/admin/",
        "/static/",
        "/mediafiles/",
        "/logout/",
    )

    def __init__(self, get_response):
        self.get_response = get_response

        self.exempt_prefixes = self._BASE_EXEMPT
        """ if settings.DEBUG:
            self.exempt_prefixes = (
                self._BASE_EXEMPT + (settings.MEDIA_URL,)
            )
        else:
            self.exempt_prefixes = self._BASE_EXEMPT """

    def __call__(self, request):
        user = request.user

        if (
            user.is_authenticated
            and getattr(user, "role", None) == "student"
            and not request.path.startswith(self.exempt_prefixes)
        ):
            try:
                profile = user.student_profile
            except StudentProfile.DoesNotExist:
                profile = None

            if profile and not profile.is_profile_complete():
                return redirect("complete_profile")

        return self.get_response(request)