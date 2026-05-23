from django import forms
from django.utils import timezone
from class_sessions.models import ClassSession


class AttendanceSessionEditForm(forms.ModelForm):

    class Meta:

        model = ClassSession

        fields = [
            "session_date",
            "session_time"
        ]

        widgets = {

            "session_date": forms.DateInput(
                attrs={
                    "type": "date",
                    "max": timezone.localdate().isoformat()
                }
            ),

            "session_time": forms.TimeInput(
                format="%H:%M",
                attrs={
                    "type": "time",
                    "step": "60"
                }
            ),

        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields["session_time"].input_formats = [
            "%H:%M"
        ]

    def clean_session_date(self):

        session_date = self.cleaned_data["session_date"]

        if session_date > timezone.localdate():

            raise forms.ValidationError(
                "Future dates are not allowed."
            )

        return session_date