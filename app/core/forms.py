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


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "application/pdf"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single = super().clean
        if isinstance(data, (list, tuple)):
            return [single(d, initial) for d in data]
        return single(data, initial)

class ComposeEmailForm(forms.Form):
    subject = forms.CharField(
        max_length=255,
        widget=forms.TextInput(attrs={"placeholder": "Subject"}),
    )
    body = forms.CharField(
        widget=forms.Textarea(attrs={"placeholder": "Write your message…", "rows": 10}),
    )

    attachments = MultipleFileField(required=False)

    def clean_attachments(self):
        files = self.cleaned_data.get("attachments") or []
        total = 0
        for f in files:
            is_pdf = f.content_type == "application/pdf" or f.name.lower().endswith(".pdf")
            if not is_pdf:
                raise forms.ValidationError("Only PDF files can be attached.")
            total += f.size
        if total > 10 * 1024 * 1024:
            raise forms.ValidationError("Attachments exceed 10 MB.")
        return files
