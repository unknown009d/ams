from django import forms
from .models import Batch
from teachers.models import TeacherProfile


class BatchCreateForm(forms.ModelForm):
    assigned_teacher = forms.ModelChoiceField(
        queryset=TeacherProfile.objects.select_related("user").all(),
        required=False,
        empty_label="Select a teacher"
    )

    class Meta:
        model = Batch
        fields = ["name", "assigned_teacher"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assigned_teacher"].label_from_instance = lambda obj: (
            f"{obj.user.full_name} ({obj.employee_id or 'No ID'})"
        )