from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import (
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views.generic import CreateView, TemplateView, UpdateView

from .forms import (
    CustomPasswordResetForm,
    CustomSetPasswordForm,
    UserProfileForm,
    UserRegisterForm,
)
from .models import User


class RegisterView(SuccessMessageMixin, CreateView):
    """Регистрация нового пользователя."""

    form_class = UserRegisterForm
    template_name = "users/register.html"
    success_url = reverse_lazy("users:login")
    success_message = "Регистрация прошла успешно! Теперь вы можете войти в систему."


@method_decorator(login_required, name="dispatch")
class ProfileView(SuccessMessageMixin, UpdateView):
    """Профиль пользователя."""

    model = User
    form_class = UserProfileForm
    template_name = "users/profile.html"
    success_url = reverse_lazy("users:profile")
    success_message = "Профиль успешно обновлен"

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):
        # Обработка загрузки аватарки
        response = super().form_valid(form)

        # Сохраняем файл аватарки
        if "avatar" in self.request.FILES:
            self.object.avatar = self.request.FILES["avatar"]
            self.object.save()

        return response


class CustomPasswordResetView(SuccessMessageMixin, PasswordResetView):
    """Восстановление пароля."""

    form_class = CustomPasswordResetForm
    template_name = "users/password_reset.html"
    email_template_name = "users/password_reset_email.html"
    success_url = reverse_lazy("users:password_reset_done")
    success_message = "Инструкции по восстановлению пароля отправлены на ваш email"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["EMAIL_DEMO_MODE"] = getattr(settings, "EMAIL_DEMO_MODE", False)
        return context

    def form_valid(self, form):
        # В демо-режиме выводим email в консоль
        if hasattr(self.request, "user") and self.request.user.is_authenticated:
            return redirect("mailings:home")

        response = super().form_valid(form)

        # В демо-режиме показываем информацию
        from django.conf import settings

        if getattr(settings, "EMAIL_DEMO_MODE", False):
            from django.contrib import messages

            messages.info(
                self.request,
                "В демо-режиме email не отправляются. "
                "Проверьте консоль сервера для просмотра деталей.",
            )

            # Выводим ссылку в консоль для тестирования
            import sys

            print("\n" + "=" * 60)
            print("ДЕМО РЕЖИМ: Ссылка для восстановления пароля:")
            print("=" * 60)

            # Генерируем тестовую ссылку
            from django.contrib.auth.tokens import default_token_generator
            from django.urls import reverse, reverse_lazy
            from django.utils.encoding import force_bytes
            from django.utils.http import urlsafe_base64_encode

            email = form.cleaned_data["email"]
            try:
                user = User.objects.get(email=email)
                uid = urlsafe_base64_encode(force_bytes(user.pk))
                token = default_token_generator.make_token(user)

                reset_url = (
                    f"{self.request.scheme}://{self.request.get_host()}"
                    f"{reverse('users:password_reset_confirm', kwargs={'uidb64': uid, 'token': token})}"
                )

                print(f"Email: {email}")
                print(f"Ссылка для восстановления: {reset_url}")
                print("=" * 60 + "\n")

            except User.DoesNotExist:
                print(f"Пользователь с email {email} не найден")
                print("=" * 60 + "\n")

        return response


class CustomPasswordResetDoneView(PasswordResetDoneView):
    """Страница подтверждения отправки инструкций."""

    template_name = "users/password_reset_done.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["EMAIL_DEMO_MODE"] = getattr(settings, "EMAIL_DEMO_MODE", False)
        return context


class CustomPasswordResetConfirmView(SuccessMessageMixin, PasswordResetConfirmView):
    """Установка нового пароля."""

    form_class = CustomSetPasswordForm
    template_name = "users/password_reset_confirm.html"
    success_url = reverse_lazy("users:password_reset_complete")
    success_message = "Пароль успешно изменен"


class CustomPasswordResetCompleteView(PasswordResetCompleteView):
    """Страница успешного изменения пароля."""

    template_name = "users/password_reset_complete.html"
