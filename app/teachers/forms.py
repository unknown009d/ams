from django import forms
from .models import TeacherProfile
from django.contrib.auth import get_user_model

User = get_user_model()

class TeacherCreateForm(forms.Form):
    full_name = forms.CharField(max_length=255)
    email = forms.EmailField()
    # password = forms.CharField(widget=forms.PasswordInput)
    # confirm_password = forms.CharField(widget=forms.PasswordInput)
    employee_id = forms.CharField(max_length=50, required=False)
    department = forms.CharField(max_length=100, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["full_name"].widget.attrs.update({
            "placeholder": "eg. Ronit Paul"
        })
        self.fields["email"].widget.attrs.update({
            "placeholder": "eg. ronit.nielitagt@gmail.com"
        })
        # self.fields["password"].widget.attrs.update({
        #     "placeholder": "Enter a strong password"
        # })
        # self.fields["confirm_password"].widget.attrs.update({
        #     "placeholder": "Re-enter the same password"
        # })
        self.fields["employee_id"].widget.attrs.update({
            "placeholder": "eg. NA-120/C"
        })
        self.fields["department"].widget.attrs.update({
            "placeholder": "eg. Technical"
        })

    def clean(self):
        cleaned_data = super().clean()
        # password = cleaned_data.get("password")
        # confirm_password = cleaned_data.get("confirm_password")

        # if password and confirm_password and password != confirm_password:
        #     raise forms.ValidationError("Passwords do not match.")

        return cleaned_data

class TeacherProfileUpdateForm(forms.ModelForm):
    full_name = forms.CharField(max_length=150, required=True)
    email = forms.EmailField(required=False, disabled=True)

    class Meta:
        model = TeacherProfile
        fields = ["employee_id", "department"]

    def __init__(self, *args, can_edit_email=False, **kwargs):
        super().__init__(*args, **kwargs)

        self.can_edit_email = can_edit_email

        if self.instance and self.instance.user_id:
            self.fields["full_name"].initial = self.instance.user.full_name
            self.fields["email"].initial = self.instance.user.email

        # Admins can change the login email; teachers editing themselves cannot.
        if can_edit_email:
            self.fields["email"].disabled = False
            self.fields["email"].required = True

        self.order_fields(["email", "full_name", "employee_id", "department"])

        for field in self.fields.values():
            field.widget.attrs.update({"class": "form-control"})

    def clean_employee_id(self):
        return self.cleaned_data.get("employee_id") or None

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()

        if not self.can_edit_email:
            return email

        if not email:
            raise forms.ValidationError("Email is required.")

        clash = (
            User.objects.filter(email__iexact=email)
            .exclude(pk=self.instance.user_id)
            .exists()
        )
        if clash:
            raise forms.ValidationError("Another account already uses this email.")

        return email

    def save(self, commit=True):
        teacher = super().save(commit=False)
        teacher.user.full_name = self.cleaned_data["full_name"]

        if self.can_edit_email:
            teacher.user.email = self.cleaned_data["email"]

        if commit:
            teacher.user.save()
            teacher.save()
        return teacher