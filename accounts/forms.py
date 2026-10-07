from django import forms
from django.conf import settings
from django.contrib.auth.forms import UserCreationForm

from .models import User


class SignUpForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email", "department")

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        allowed = getattr(settings, "ALLOWED_SIGNUP_EMAIL_DOMAINS", [])
        if allowed and email.split("@")[-1] not in allowed:
            raise forms.ValidationError("Please use your company email address.")
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email