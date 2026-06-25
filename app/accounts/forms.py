from django import forms
from django.contrib.auth import get_user_model

from batches.models import Centre
from .models import CenterCoordinatorProfile

User = get_user_model()


# -----------------------
# LOGIN FORM (your existing)
# -----------------------
class LoginForm(forms.Form):

    email = forms.EmailField(
        widget=forms.EmailInput(attrs={
            "class": "form-control",
            "placeholder": "Enter email",
        })
    )

    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Enter password",
        })
    )


# -----------------------
# CENTER COORDINATOR FORM
# -----------------------
class CenterCoordinatorForm(forms.ModelForm):

    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Enter password",
        })
    )

    centres = forms.ModelMultipleChoiceField(
        queryset=Centre.objects.all(),
        widget=forms.CheckboxSelectMultiple
    )

    class Meta:
        model = User
        fields = ["full_name", "email", "password"]

        widgets = {
            "full_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter full name",
            }),
            "email": forms.EmailInput(attrs={
                "class": "form-control",
                "placeholder": "Enter email",
            }),
        }

    def save(self, commit=True):

        user = super().save(commit=False)

        user.role = "center_coordinator"
        user.set_password(self.cleaned_data["password"])

        if commit:
            user.save()

            profile = CenterCoordinatorProfile.objects.create(
                user=user
            )

            profile.centres.set(self.cleaned_data["centres"])

        return user