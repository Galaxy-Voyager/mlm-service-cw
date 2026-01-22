from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.core.cache import cache
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.cache import cache_page
from django.views.decorators.http import require_POST
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from users.models import User

from .cache_utils import CacheKeys
from .forms import ClientForm, MailingForm, MessageForm
from .models import Client, Mailing, MailingAttempt, Message
from .services import MailingService


class ManagerRequiredMixin(UserPassesTestMixin):
    """Миксин для проверки, что пользователь - менеджер."""

    def test_func(self):
        return (
            self.request.user.groups.filter(name="Менеджеры").exists()
            or self.request.user.is_superuser
        )

    def handle_no_permission(self):
        messages.error(self.request, "Доступ запрещен. Требуются права менеджера.")
        return redirect("mailings:home")


class ManagerOrOwnerRequiredMixin:
    """Миксин для проверки, что пользователь менеджер или владелец."""

    def test_func(self):
        if self.request.user.is_superuser:
            return True

        if self.request.user.groups.filter(name="Менеджеры").exists():
            return True

        obj = self.get_object()
        return obj.owner == self.request.user

    def get_queryset(self):
        qs = super().get_queryset()

        # Менеджеры видят все
        if (
            self.request.user.groups.filter(name="Менеджеры").exists()
            or self.request.user.is_superuser
        ):
            return qs

        # Обычные пользователи видят только свои
        return qs.filter(owner=self.request.user)


class ManagerDashboardView(ManagerRequiredMixin, TemplateView):
    """Панель управления для менеджеров (с кешированием)."""

    template_name = "mailings/manager_dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Пробуем получить данные из кеша
        cache_key = CacheKeys.manager_dashboard()
        cached_data = cache.get(cache_key)

        if cached_data:
            context.update(cached_data)
            context["cached"] = True
        else:
            # Статистика для менеджеров
            total_users = User.objects.count()
            active_users = User.objects.filter(is_active=True, is_blocked=False).count()
            blocked_users = User.objects.filter(is_blocked=True).count()

            total_mailings_all = Mailing.objects.count()
            active_mailings_all = Mailing.objects.filter(
                status=Mailing.Status.STARTED
            ).count()

            recent_mailings = Mailing.objects.select_related(
                "owner", "message"
            ).order_by("-created_at")[:10]
            recent_users = User.objects.order_by("-date_joined")[:10]

            data = {
                "total_users": total_users,
                "active_users": active_users,
                "blocked_users": blocked_users,
                "total_mailings_all": total_mailings_all,
                "active_mailings_all": active_mailings_all,
                "recent_mailings": recent_mailings,
                "recent_users": recent_users,
            }

            # Сохраняем в кеш на 2 минуты
            cache.set(cache_key, data, timeout=120)
            context.update(data)
            context["cached"] = False

        return context


class AllUsersListView(ManagerRequiredMixin, ListView):
    """Список всех пользователей для менеджеров."""

    model = User
    template_name = "mailings/all_users_list.html"
    context_object_name = "users"
    paginate_by = 20
    ordering = ["-date_joined"]

    def get_queryset(self):
        return User.objects.all().order_by(*self.ordering)


class UserBlockToggleView(ManagerRequiredMixin, View):
    """Блокировка/разблокировка пользователя."""

    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)

        # Нельзя блокировать суперпользователей
        if user.is_superuser:
            messages.error(request, "Нельзя заблокировать суперпользователя")
            return redirect("mailings:all_users")

        # Переключаем статус блокировки
        user.is_blocked = not user.is_blocked
        user.save()

        action = "заблокирован" if user.is_blocked else "разблокирован"
        messages.success(request, f"Пользователь {user.email} {action}")

        return redirect("mailings:all_users")


class AllMailingsListView(ManagerRequiredMixin, ListView):
    """Список всех рассылок для менеджеров."""

    model = Mailing
    template_name = "mailings/all_mailings_list.html"
    context_object_name = "mailings"
    paginate_by = 20
    ordering = ["-created_at"]

    def get_queryset(self):
        return Mailing.objects.select_related("owner", "message").order_by(
            *self.ordering
        )


class MailingDisableView(ManagerRequiredMixin, View):
    """Отключение рассылки менеджером."""

    def post(self, request, pk):
        mailing = get_object_or_404(Mailing, pk=pk)

        # Отключаем рассылку (устанавливаем end_time в прошлое)
        from django.utils import timezone

        mailing.end_time = timezone.now()
        mailing.update_status()
        mailing.save()

        messages.success(request, f"Рассылка #{mailing.id} отключена")

        # Логируем действие
        from django.contrib.admin.models import CHANGE, LogEntry
        from django.contrib.contenttypes.models import ContentType

        LogEntry.objects.log_action(
            user_id=request.user.id,
            content_type_id=ContentType.objects.get_for_model(mailing).id,
            object_id=mailing.id,
            object_repr=str(mailing),
            action_flag=CHANGE,
            change_message="Отключена менеджером",
        )

        return redirect("mailings:all_mailings")


class HomeView(TemplateView):
    """Главная страница с общей статистикой (с кешированием)."""

    template_name = "mailings/home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Пробуем получить статистику из кеша
        cache_key = CacheKeys.home_stats()
        cached_stats = cache.get(cache_key)

        # Общая статистика для всех пользователей
        total_mailings = Mailing.objects.count()

        # Активные рассылки (текущее время между start_time и end_time)
        now = timezone.now()
        active_mailings = Mailing.objects.filter(
            start_time__lte=now, end_time__gte=now
        ).count()

        # Уникальные клиенты
        unique_clients = Client.objects.values("email").distinct().count()

        stats = {
            "total_mailings": total_mailings,
            "active_mailings": active_mailings,
            "unique_clients": unique_clients,
        }

        # Сохраняем в кеш на 5 минут
        cache.set(cache_key, stats, timeout=300)
        context.update(stats)
        context["cached"] = False

        return context


class OwnerRequiredMixin:
    """Миксин для проверки владельца объекта."""

    def get_queryset(self):
        """Возвращает только объекты текущего пользователя."""
        qs = super().get_queryset()
        return qs.filter(owner=self.request.user)

    def test_func(self):
        """Проверка, что пользователь - владелец объекта."""
        if self.request.user.is_superuser:
            return True

        obj = self.get_object()
        return obj.owner == self.request.user


# ===== КЛИЕНТЫ =====


class ClientListView(LoginRequiredMixin, ListView, ManagerOrOwnerRequiredMixin):
    """Список клиентов текущего пользователя."""

    model = Client
    template_name = "mailings/client_list.html"
    context_object_name = "clients"
    paginate_by = 10

    @method_decorator(cache_page(60 * 5))  # Кешируем на 5 минут
    def dispatch(self, *args, **kwargs):
        return super().dispatch(*args, **kwargs)

    def get_queryset(self):
        return Client.objects.filter(owner=self.request.user).order_by("-created_at")


class ClientCreateView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    """Создание нового клиента."""

    model = Client
    form_class = ClientForm
    template_name = "mailings/client_form.html"
    success_url = reverse_lazy("mailings:client_list")
    success_message = "Клиент успешно создан"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class ClientUpdateView(
    LoginRequiredMixin, OwnerRequiredMixin, SuccessMessageMixin, UpdateView
):
    """Редактирование клиента."""

    model = Client
    form_class = ClientForm
    template_name = "mailings/client_form.html"
    success_url = reverse_lazy("mailings:client_list")
    success_message = "Клиент успешно обновлен"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class ClientDeleteView(LoginRequiredMixin, OwnerRequiredMixin, DeleteView):
    """Удаление клиента."""

    model = Client
    template_name = "mailings/client_confirm_delete.html"
    success_url = reverse_lazy("mailings:client_list")
    success_message = "Клиент успешно удален"

    def delete(self, request, *args, **kwargs):
        from django.contrib import messages

        messages.success(request, self.success_message)
        return super().delete(request, *args, **kwargs)


# ===== СООБЩЕНИЯ =====


class MessageListView(LoginRequiredMixin, ListView, ManagerOrOwnerRequiredMixin):
    """Список сообщений текущего пользователя."""

    model = Message
    template_name = "mailings/message_list.html"
    context_object_name = "messages"
    paginate_by = 10

    @method_decorator(cache_page(60 * 5))  # Кешируем на 5 минут
    def dispatch(self, *args, **kwargs):
        return super().dispatch(*args, **kwargs)

    def get_queryset(self):
        return Message.objects.filter(owner=self.request.user).order_by("-created_at")


class MessageCreateView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    """Создание нового сообщения."""

    model = Message
    form_class = MessageForm
    template_name = "mailings/message_form.html"
    success_url = reverse_lazy("mailings:message_list")
    success_message = "Сообщение успешно создано"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class MessageUpdateView(
    LoginRequiredMixin, OwnerRequiredMixin, SuccessMessageMixin, UpdateView
):
    """Редактирование сообщения."""

    model = Message
    form_class = MessageForm
    template_name = "mailings/message_form.html"
    success_url = reverse_lazy("mailings:message_list")
    success_message = "Сообщение успешно обновлено"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class MessageDeleteView(LoginRequiredMixin, OwnerRequiredMixin, DeleteView):
    """Удаление сообщения."""

    model = Message
    template_name = "mailings/message_confirm_delete.html"
    success_url = reverse_lazy("mailings:message_list")
    success_message = "Сообщение успешно удалено"

    def delete(self, request, *args, **kwargs):
        from django.contrib import messages

        messages.success(request, self.success_message)
        return super().delete(request, *args, **kwargs)


# ===== РАССЫЛКИ =====


class MailingListView(LoginRequiredMixin, ListView, ManagerOrOwnerRequiredMixin):
    """Список рассылок текущего пользователя."""

    model = Mailing
    template_name = "mailings/mailing_list.html"
    context_object_name = "mailings"
    paginate_by = 10

    @method_decorator(cache_page(60 * 5))  # Кешируем на 5 минут
    def dispatch(self, *args, **kwargs):
        return super().dispatch(*args, **kwargs)

    def get_queryset(self):
        queryset = Mailing.objects.filter(owner=self.request.user)

        # Обновляем статусы перед отображением
        for mailing in queryset:
            mailing.update_status()

        return queryset.order_by("-created_at")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Статистика по рассылкам пользователя
        user_mailings = Mailing.objects.filter(owner=self.request.user)

        context["total_user_mailings"] = user_mailings.count()
        context["active_user_mailings"] = user_mailings.filter(
            status=Mailing.Status.STARTED
        ).count()
        context["completed_user_mailings"] = user_mailings.filter(
            status=Mailing.Status.COMPLETED
        ).count()

        return context


class MailingDetailView(LoginRequiredMixin, OwnerRequiredMixin, DetailView):
    """Детальный просмотр рассылки."""

    model = Mailing
    template_name = "mailings/mailing_detail.html"
    context_object_name = "mailing"

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        # Обновляем статус при просмотре
        obj.update_status()
        return obj

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Статистика по попыткам для этой рассылки
        attempts = MailingAttempt.objects.filter(mailing=self.object)

        context["attempts"] = attempts.order_by("-attempt_time")
        context["success_count"] = attempts.filter(status="success").count()
        context["failure_count"] = attempts.filter(status="failure").count()
        context["total_attempts"] = attempts.count()

        return context


class MailingCreateView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    """Создание новой рассылки."""

    model = Mailing
    form_class = MailingForm
    template_name = "mailings/mailing_form.html"
    success_url = reverse_lazy("mailings:mailing_list")
    success_message = "Рассылка успешно создана"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        # Устанавливаем начальный статус
        response = super().form_valid(form)
        self.object.update_status()
        return response


class MailingUpdateView(
    LoginRequiredMixin, OwnerRequiredMixin, SuccessMessageMixin, UpdateView
):
    """Редактирование рассылки."""

    model = Mailing
    form_class = MailingForm
    template_name = "mailings/mailing_form.html"
    success_url = reverse_lazy("mailings:mailing_list")
    success_message = "Рассылка успешно обновлена"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        response = super().form_valid(form)
        # Обновляем статус после редактирования
        self.object.update_status()
        return response


class MailingDeleteView(LoginRequiredMixin, OwnerRequiredMixin, DeleteView):
    """Удаление рассылки."""

    model = Mailing
    template_name = "mailings/mailing_confirm_delete.html"
    success_url = reverse_lazy("mailings:mailing_list")
    success_message = "Рассылка успешно удалена"

    def delete(self, request, *args, **kwargs):
        from django.contrib import messages

        messages.success(request, self.success_message)
        return super().delete(request, *args, **kwargs)


# ===== ПОПЫТКИ РАССЫЛОК =====


class MailingAttemptListView(LoginRequiredMixin, ListView):
    """Список попыток рассылок текущего пользователя."""

    model = MailingAttempt
    template_name = "mailings/attempt_list.html"
    context_object_name = "attempts"
    paginate_by = 20

    def get_queryset(self):
        # Получаем попытки только для рассылок текущего пользователя
        user_mailings = Mailing.objects.filter(owner=self.request.user)
        return (
            MailingAttempt.objects.filter(mailing__in=user_mailings)
            .select_related("mailing", "client")
            .order_by("-attempt_time")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Статистика по попыткам
        user_mailings = Mailing.objects.filter(owner=self.request.user)
        attempts = MailingAttempt.objects.filter(mailing__in=user_mailings)

        context["total_attempts"] = attempts.count()
        context["success_count"] = attempts.filter(status="success").count()
        context["failure_count"] = attempts.filter(status="failure").count()

        return context


# ===== ОТПРАВКА РАССЫЛОК =====


@login_required
@require_POST
def send_mailing_now(request, pk):
    """Отправка рассылки по требованию через интерфейс."""
    mailing = get_object_or_404(Mailing, pk=pk, owner=request.user)

    # Проверяем права доступа
    if mailing.owner != request.user and not request.user.is_superuser:
        messages.error(request, "У вас нет прав для отправки этой рассылки")
        return redirect("mailings:mailing_list")

    # Отправляем рассылку
    success, message = MailingService.send_mailing(pk, request.user.id)

    if success:
        messages.success(request, f"Рассылка отправлена: {message}")
    else:
        messages.error(request, f"Ошибка отправки: {message}")

    return redirect("mailings:mailing_detail", pk=pk)


@login_required
def send_test_email_view(request):
    """Отправка тестового письма для проверки настроек."""
    if request.method == "POST":
        email = request.POST.get("email")
        if email:
            success, message = MailingService.send_test_email(email)

            if success:
                messages.success(request, message)
            else:
                messages.error(request, message)

        return redirect("mailings:mailing_list")

    return redirect("mailings:mailing_list")


# Обновляем MailingDetailView для добавления кнопки отправки
class MailingDetailView(LoginRequiredMixin, OwnerRequiredMixin, DetailView):
    """Детальный просмотр рассылки (обновленная версия)."""

    model = Mailing
    template_name = "mailings/mailing_detail.html"
    context_object_name = "mailing"

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        # Обновляем статус при просмотре
        obj.update_status()
        return obj

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Статистика по попыткам для этой рассылки
        attempts = MailingAttempt.objects.filter(mailing=self.object)

        # Проверяем, можно ли отправить рассылку сейчас
        now = timezone.now()
        can_send_now = (
            self.object.start_time <= now <= self.object.end_time
            and self.object.status == Mailing.Status.STARTED
        )

        context.update(
            {
                "attempts": attempts.order_by("-attempt_time"),
                "success_count": attempts.filter(status="success").count(),
                "failure_count": attempts.filter(status="failure").count(),
                "total_attempts": attempts.count(),
                "can_send_now": can_send_now,
                "now": now,
            }
        )

        return context


class DemoInfoView(TemplateView):
    """Страница с информацией о демо-режиме."""

    template_name = "mailings/demo_info.html"


# ===== УПРАВЛЕНИЕ КЕШЕМ =====
class CacheMonitorView(ManagerRequiredMixin, TemplateView):
    """Мониторинг кеша Redis."""

    template_name = "mailings/cache_monitor.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from .cache_utils import cache_stats

        context["cache_stats"] = cache_stats()
        return context


class ClearCacheView(ManagerRequiredMixin, View):
    """Очистка кеша."""

    def get(self, request):
        from django.core.cache import cache

        cache.clear()

        from django.contrib import messages

        messages.success(request, "Кеш успешно очищен")

        return_to = request.GET.get("return_to", "cache_monitor")
        if return_to == "manager_dashboard":
            return redirect("mailings:manager_dashboard")
        return redirect("mailings:cache_monitor")


class WarmupCacheView(ManagerRequiredMixin, View):
    """Прогрев кеша."""

    def post(self, request):
        from django.contrib import messages
        from django.core.cache import cache

        from mailings.models import Client, Mailing
        from users.models import User

        from .cache_utils import CacheKeys

        # Прогреваем часто используемые данные
        # 1. Статистика главной страницы
        from .views import HomeView

        home_view = HomeView()
        home_view.get_context_data()

        # 2. Статистика панели менеджера
        cache_key = CacheKeys.manager_dashboard()
        if not cache.get(cache_key):
            total_users = User.objects.count()
            active_mailings = Mailing.objects.filter(status="started").count()
            cache.set(
                cache_key,
                {
                    "total_users": total_users,
                    "active_mailings_all": active_mailings,
                },
                timeout=120,
            )

        messages.success(request, "Кеш успешно прогрет")
        return redirect("mailings:cache_monitor")


class TestCacheView(ManagerRequiredMixin, View):
    """Тестирование кеша."""

    def post(self, request):
        import time

        from django.contrib import messages
        from django.core.cache import cache

        # Простой тест
        test_key = f"test_{int(time.time())}"
        test_value = {"test": "data", "time": time.time()}

        cache.set(test_key, test_value, timeout=60)
        cached = cache.get(test_key)

        if cached:
            messages.success(request, "Кеш работает корректно")
        else:
            messages.error(request, "Ошибка работы кеша")

        return redirect("mailings:cache_monitor")
