from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from .models import Client, Mailing, Message


class ClientForm(forms.ModelForm):
    """Форма для создания и редактирования клиентов."""

    class Meta:
        model = Client
        fields = ["email", "full_name", "comment"]
        widgets = {
            "email": forms.EmailInput(
                attrs={"class": "form-control", "placeholder": _("client@example.com")}
            ),
            "full_name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": _("John Doe")}
            ),
            "comment": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": _("Additional information about client"),
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.user:
            instance.owner = self.user
        if commit:
            instance.save()
        return instance


class MessageForm(forms.ModelForm):
    """Форма для создания и редактирования сообщений."""

    class Meta:
        model = Message
        fields = ["subject", "body"]
        widgets = {
            "subject": forms.TextInput(
                attrs={"class": "form-control", "placeholder": _("Newsletter subject")}
            ),
            "body": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 10,
                    "placeholder": _("Email content..."),
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.user:
            instance.owner = self.user
        if commit:
            instance.save()
        return instance


class MailingForm(forms.ModelForm):
    """Форма для создания и редактирования рассылок."""

    recipients = forms.ModelMultipleChoiceField(
        queryset=Client.objects.none(),
        widget=forms.SelectMultiple(attrs={"class": "form-control"}),
        required=True,
    )

    class Meta:
        model = Mailing
        fields = ["start_time", "end_time", "message", "recipients"]
        widgets = {
            "start_time": forms.DateTimeInput(
                attrs={"class": "form-control", "type": "datetime-local"}
            ),
            "end_time": forms.DateTimeInput(
                attrs={"class": "form-control", "type": "datetime-local"}
            ),
            "message": forms.Select(attrs={"class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)

        # Фильтруем получателей только для текущего пользователя
        if self.user:
            self.fields["recipients"].queryset = Client.objects.filter(owner=self.user)
            self.fields["message"].queryset = Message.objects.filter(owner=self.user)

    def clean(self):
        cleaned_data = super().clean()
        start_time = cleaned_data.get("start_time")
        end_time = cleaned_data.get("end_time")

        if start_time and end_time:
            # Убрали проверку на past
            # if start_time < timezone.now():
            #     raise ValidationError(_('Start time cannot be in the past'))

            if start_time >= end_time:
                raise ValidationError(_("Start time must be earlier than end time"))

        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.user:
            instance.owner = self.user

        if commit:
            instance.save()
            self.save_m2m()  # Сохраняем many-to-many отношения

        return instance
