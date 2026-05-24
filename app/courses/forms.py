from django import forms
from .models import Course, CourseType


class CourseCreateForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ["course_type", "name"]

        labels = {
            "course_type": "Course Type",
            "name": "Course Name",
        }

        widgets = {
            "name": forms.TextInput(attrs={
                "placeholder": "Enter course name"
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["course_type"].queryset = CourseType.objects.all()
        self.fields["course_type"].empty_label = "Select Course Type"
        
class CourseTypeCreateForm(forms.ModelForm):
    class Meta:
        model = CourseType
        fields = ["name"]

        labels = {
            "name": "Course Type Name",
        }

        widgets = {
            "name": forms.TextInput(attrs={
                "placeholder": "Enter course type name",
                "class": "form-input",
            }),
        }