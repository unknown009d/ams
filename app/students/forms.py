from django import forms
from students.models import StudentProfile


class StudentSignupForm(forms.Form):
    full_name = forms.CharField(max_length=255)
    email = forms.EmailField()
    address = forms.CharField(widget=forms.Textarea, required=False)
    phone_number = forms.CharField(max_length=15)
    aadhar_no = forms.CharField(max_length=12)
    roll_number = forms.CharField(max_length=50)


class StudentSignupExtraForm(forms.Form):
    full_name = forms.CharField(max_length=255)
    address = forms.CharField(widget=forms.Textarea, required=False)
    phone_number = forms.CharField(max_length=15)
    aadhar_no = forms.CharField(max_length=12)
    roll_number = forms.CharField(max_length=50)

    def signup(self, request, user):
        user.full_name = self.cleaned_data["full_name"]
        user.role = "student"
        user.save()

        StudentProfile.objects.create(
            user=user,
            address=self.cleaned_data.get("address"),
            phone_number=self.cleaned_data["phone_number"],
            aadhar_no=self.cleaned_data["aadhar_no"],
            roll_number=self.cleaned_data["roll_number"],
        )
class StudentProfileEditForm(forms.ModelForm):
    full_name = forms.CharField(max_length=150, required=True)

    class Meta:
        model = StudentProfile
        exclude = ["user", "created_at", "updated_at"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance and self.instance.user:
            self.fields["full_name"].initial = self.instance.user.full_name

        for field in self.fields.values():
            field.widget.attrs.update({
                "class": "form-control"
            })

    def save(self, commit=True):
        student = super().save(commit=False)

        student.user.full_name = self.cleaned_data["full_name"]

        if commit:
            student.user.save()
            student.save()

        return student