from django import forms

from .models import Batch, Centre
from courses.models import Course
from teachers.models import TeacherProfile
from accounts.models import CenterCoordinatorProfile


# =========================================================
# ADMIN BATCH FORM
# =========================================================
class BatchCreateForm(forms.ModelForm):

    class Meta:
        model = Batch
        fields = [
            "centre",
            "course",
            "name",
            "assigned_teacher",
            "whatsapp_link",
            "start_date",
            "end_date",
            "start_time",
            "end_time",
        ]

        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)

        self.fields["course"].queryset = Course.objects.filter(
            is_active=True
        ).select_related("course_type")

        self.fields["assigned_teacher"].queryset = TeacherProfile.objects.select_related(
            "user"
        ).filter(
            user__is_active=True
        ).order_by("user__full_name")

        # =========================
        # CENTRE FILTER (ROLE SAFE)
        # =========================
        if user and user.role == "center_coordinator":
            coordinator = CenterCoordinatorProfile.objects.filter(user=user).first()

            if coordinator:
                self.fields["centre"].queryset = coordinator.centres.filter(
                    is_active=True
                ).order_by("centre_name")
            else:
                self.fields["centre"].queryset = Centre.objects.filter(
                    is_active=True
                ).order_by("centre_name")
        else:
            self.fields["centre"].queryset = Centre.objects.filter(
                is_active=True
            ).order_by("centre_name")

        self.fields["centre"].empty_label = "Select centre"
        self.fields["course"].empty_label = "Select Course"
        self.fields["assigned_teacher"].empty_label = "Select Teacher"

        self.fields["whatsapp_link"].widget.attrs.update({
            "placeholder": "https://chat.whatsapp.com/",
        })

        for field in self.fields.values():
            field.widget.attrs.update({"class": "form-control"})

        self.fields["name"].widget.attrs.update({
            "placeholder": "Enter unique batch name"
        })

        self.fields["name"].required = True
        self.fields["assigned_teacher"].required = True


# =========================================================
# TEACHER BATCH FORM
# =========================================================
class TeacherBatchCreateForm(forms.ModelForm):

    class Meta:
        model = Batch
        fields = [
            "centre",
            "course",
            "name",
            "whatsapp_link",
            "start_date",
            "end_date",
            "start_time",
            "end_time",
        ]

        widgets = {
            "whatsapp_link": forms.URLInput(attrs={
                "placeholder": "https://chat.whatsapp.com/"
            }),
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)

        self.fields["course"].queryset = Course.objects.filter(
            is_active=True
        ).select_related("course_type")

        # =========================
        # CENTRE FILTER (ROLE SAFE)
        # =========================
        if user and user.role == "center_coordinator":
            coordinator = CenterCoordinatorProfile.objects.filter(user=user).first()

            if coordinator:
                self.fields["centre"].queryset = coordinator.centres.filter(
                    is_active=True
                ).order_by("centre_name")
            else:
                self.fields["centre"].queryset = Centre.objects.filter(
                    is_active=True
                ).order_by("centre_name")
        else:
            self.fields["centre"].queryset = Centre.objects.filter(
                is_active=True
            ).order_by("centre_name")

        self.fields["centre"].empty_label = "Select centre"
        self.fields["course"].empty_label = "Select Course"

        for field in self.fields.values():
            field.widget.attrs.update({"class": "form-control"})

        self.fields["name"].widget.attrs.update({
            "placeholder": "Enter unique batch name",
            "class": "fill-space"
        })


# =========================================================
# EDIT BATCH FORM
# =========================================================
class BatchEditForm(forms.ModelForm):

    class Meta:
        model = Batch
        fields = [
            "centre",
            "name",
            "course",
            "assigned_teacher",
            "whatsapp_link",
            "start_date",
            "end_date",
            "start_time",
            "end_time",
        ]

        widgets = {
            "whatsapp_link": forms.URLInput(attrs={
                "placeholder": "https://chat.whatsapp.com/"
            }),
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)

        self.fields["course"].queryset = Course.objects.filter(
            is_active=True
        ).select_related("course_type")

        self.fields["assigned_teacher"].queryset = TeacherProfile.objects.select_related(
            "user"
        ).filter(
            user__is_active=True
        ).order_by("user__full_name")

        # =========================
        # CENTRE FILTER (ROLE SAFE)
        # =========================
        if user and user.role == "center_coordinator":
            coordinator = CenterCoordinatorProfile.objects.filter(user=user).first()

            if coordinator:
                self.fields["centre"].queryset = coordinator.centres.filter(
                    is_active=True
                ).order_by("centre_name")
            else:
                self.fields["centre"].queryset = Centre.objects.filter(
                    is_active=True
                ).order_by("centre_name")
        else:
            self.fields["centre"].queryset = Centre.objects.filter(
                is_active=True
            ).order_by("centre_name")

        self.fields["centre"].empty_label = "Select centre"
        self.fields["course"].empty_label = "Select Course"
        self.fields["assigned_teacher"].empty_label = "Select Teacher"

        for field in self.fields.values():
            field.widget.attrs.update({"class": "form-control"})

        self.fields["name"].widget.attrs.update({
            "placeholder": "Enter unique batch name"
        })


# =========================================================
# CENTRE FORM
# =========================================================
class CentreForm(forms.ModelForm):

    class Meta:
        model = Centre
        fields = [
            "centre_name",
            "centre_code",
            "address",
            "is_active",
        ]

        widgets = {
            "centre_name": forms.TextInput(attrs={
                "placeholder": "Enter centre name"
            }),
            "centre_code": forms.TextInput(attrs={
                "placeholder": "Enter centre code"
            }),
            "address": forms.Textarea(attrs={
                "rows": 3,
                "placeholder": "Enter address"
            }),
        }