from django import forms
from django.contrib.auth.forms import (
    PasswordResetForm,
    SetPasswordForm,
    UserChangeForm,
    UserCreationForm,
)
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from .models import User


class UserRegisterForm(UserCreationForm):
    """Форма регистрации пользователя."""

    email = forms.EmailField(
        label=_("Email"),
        widget=forms.EmailInput(
            attrs={"class": "form-control", "placeholder": _("your@email.com")}
        ),
    )

    password1 = forms.CharField(
        label=_("Password"),
        widget=forms.PasswordInput(
            attrs={"class": "form-control", "placeholder": _("Create password")}
        ),
    )

    password2 = forms.CharField(
        label=_("Password confirmation"),
        widget=forms.PasswordInput(
            attrs={"class": "form-control", "placeholder": _("Repeat password")}
        ),
    )

    class Meta:
        model = User
        fields = ["email", "first_name", "last_name", "phone", "country"]
        widgets = {
            "first_name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": _("First name")}
            ),
            "last_name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": _("Last name")}
            ),
            "phone": forms.TextInput(
                attrs={"class": "form-control", "placeholder": _("+7 999 123-45-67")}
            ),
            "country": forms.TextInput(
                attrs={"class": "form-control", "placeholder": _("Country")}
            ),
        }

    def clean_email(self):
        email = self.cleaned_data.get("email")
        if User.objects.filter(email=email).exists():
            raise ValidationError(_("User with this email already exists"))
        return email


class UserProfileForm(UserChangeForm):
    """Форма редактирования профиля пользователя."""

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "phone", "country", "avatar"]
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "country": forms.TextInput(attrs={"class": "form-control"}),
            "avatar": forms.FileInput(attrs={"class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Убираем поле пароля из формы
        self.fields.pop("password", None)


class CustomPasswordResetForm(PasswordResetForm):
    """Кастомная форма восстановления пароля."""

    email = forms.EmailField(
        label=_("Email"),
        widget=forms.EmailInput(
            attrs={"class": "form-control", "placeholder": _("your@email.com")}
        ),
    )


class CustomSetPasswordForm(SetPasswordForm):
    """Кастомная форма установки нового пароля."""

    new_password1 = forms.CharField(
        label=_("New password"),
        widget=forms.PasswordInput(
            attrs={"class": "form-control", "placeholder": _("New password")}
        ),
    )

    new_password2 = forms.CharField(
        label=_("New password confirmation"),
        widget=forms.PasswordInput(
            attrs={"class": "form-control", "placeholder": _("Repeat new password")}
        ),
    )
