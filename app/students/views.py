from django.contrib import messages
from django.shortcuts import render, redirect
from accounts.models import User
from .models import StudentProfile
from .forms import StudentSignupForm

def student_signup(request):
    form = StudentSignupForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"]

        if User.objects.filter(email=email).exists():
            messages.error(request, "Email already exists.")
            return render(request, "students/signup.html", {"form": form})

        if StudentProfile.objects.filter(aadhar_no=form.cleaned_data["aadhar_no"]).exists():
            messages.error(request, "Aadhar number already exists.")
            return render(request, "students/signup.html", {"form": form})

        if StudentProfile.objects.filter(roll_number=form.cleaned_data["roll_number"]).exists():
            messages.error(request, "Roll number already exists.")
            return render(request, "students/signup.html", {"form": form})

        user = User.objects.create_user(
            email=form.cleaned_data["email"],
            password=form.cleaned_data["password"],
            full_name=form.cleaned_data["full_name"],
            role="student",
            is_active=True
        )

        StudentProfile.objects.create(
            user=user,
            address=form.cleaned_data["address"],
            phone_number=form.cleaned_data["phone_number"],
            aadhar_no=form.cleaned_data["aadhar_no"],
            roll_number=form.cleaned_data["roll_number"]
        )

        messages.success(request, "Student account created successfully. Please sign in.")
        return redirect("signin")

    return render(request, "students/signup.html", {"form": form})