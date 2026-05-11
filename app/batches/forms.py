from django import forms
from .models import Batch
from courses.models import Course


class BatchCreateForm(forms.ModelForm):
    class Meta:
        model = Batch
        fields = ["course", "name", "assigned_teacher"]

        labels = {
            "course": "Course",
            "name": "Batch Name",
            "assigned_teacher": "Assign Teacher",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["course"].queryset = Course.objects.filter(is_active=True).select_related("course_type")

        self.fields["course"].empty_label = "Select Course"
        self.fields["assigned_teacher"].empty_label = "Select Teacher"

        self.fields["name"].widget.attrs.update({
            "placeholder": "Enter unique batch name"
        })
class BatchEditForm(forms.ModelForm):
    class Meta:
        model = Batch
        fields = ["name", "course", "assigned_teacher"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for field in self.fields.values():
            field.widget.attrs.update({
                "class": "form-control"
            })