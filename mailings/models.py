from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from users.models import User


class Client(models.Model):
    """Модель получателя рассылки (клиента)."""

    email = models.EmailField(
        _("email"), unique=True, help_text=_("Client email address")
    )

    full_name = models.CharField(
        _("full name"), max_length=200, help_text=_("Client full name")
    )

    comment = models.TextField(
        _("comment"), blank=True, help_text=_("Additional comments about client")
    )

    # Владелец (пользователь, который создал клиента)
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="clients",
        verbose_name=_("owner"),
        null=True,  # Временно, для миграций
        blank=True,  # Временно, для миграций
    )

    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("client")
        verbose_name_plural = _("clients")
        ordering = ["-created_at"]
        permissions = [
            ("can_view_all_clients", "Can view all clients"),
        ]

    def __str__(self):
        return f"{self.full_name} ({self.email})"

    def clean(self):
        """Валидация данных клиента."""
        if not self.email:
            raise ValidationError(_("Email is required"))

        # Проверка формата email уже выполняется полем EmailField
        super().clean()


class Message(models.Model):
    """Модель сообщения для рассылки."""

    subject = models.CharField(
        _("subject"), max_length=200, help_text=_("Email subject")
    )

    body = models.TextField(_("body"), help_text=_("Email body text"))

    # Владелец (пользователь, который создал сообщение)
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="messages",
        verbose_name=_("owner"),
        null=True,  # Временно, для миграций
        blank=True,  # Временно, для миграций
    )

    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("message")
        verbose_name_plural = _("messages")
        ordering = ["-created_at"]
        permissions = [
            ("can_view_all_messages", "Can view all messages"),
        ]

    def __str__(self):
        return self.subject

    def clean(self):
        """Валидация данных сообщения."""
        if not self.subject:
            raise ValidationError(_("Subject is required"))
        if not self.body:
            raise ValidationError(_("Body is required"))

        super().clean()


class Mailing(models.Model):
    """Модель рассылки."""

    class Status(models.TextChoices):
        CREATED = "created", _("Created")
        STARTED = "started", _("Started")
        COMPLETED = "completed", _("Completed")

    start_time = models.DateTimeField(
        _("start time"), help_text=_("Mailing start date and time")
    )

    end_time = models.DateTimeField(
        _("end time"), help_text=_("Mailing end date and time")
    )

    # Статус будет вычисляться динамически, но храним для индексации
    status = models.CharField(
        _("status"),
        max_length=20,
        choices=Status.choices,
        default=Status.CREATED,
        db_index=True,
    )

    message = models.ForeignKey(
        Message,
        on_delete=models.CASCADE,
        related_name="mailings",
        verbose_name=_("message"),
        help_text=_("Message to send"),
    )

    recipients = models.ManyToManyField(
        Client,
        related_name="mailings",
        verbose_name=_("recipients"),
        help_text=_("Clients to receive mailing"),
    )

    # Владелец (пользователь, который создал рассылку)
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="mailings",
        verbose_name=_("owner"),
        null=True,  # Временно, для миграций
        blank=True,  # Временно, для миграций
    )

    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("mailing")
        verbose_name_plural = _("mailings")
        ordering = ["-created_at"]
        permissions = [
            ("can_view_all_mailings", "Can view all mailings"),
            ("can_disable_mailing", "Can disable mailing"),
        ]

    def __str__(self):
        return f"Mailing {self.id} - {self.message.subject}"

    def update_status(self):
        """Обновляет статус рассылки на основе текущего времени."""
        now = timezone.now()

        if now < self.start_time:
            new_status = self.Status.CREATED
        elif self.start_time <= now <= self.end_time:
            new_status = self.Status.STARTED
        else:
            new_status = self.Status.COMPLETED

        # Обновляем только если статус изменился
        if self.status != new_status:
            self.status = new_status
            self.save(update_fields=["status"])

        return self.status

    def get_current_status(self):
        """Возвращает текущий статус без сохранения."""
        now = timezone.now()

        if now < self.start_time:
            return self.Status.CREATED
        elif self.start_time <= now <= self.end_time:
            return self.Status.STARTED
        else:
            return self.Status.COMPLETED

    def clean(self):
        """Валидация данных рассылки."""
        now = timezone.now()

        # if self.start_time and self.start_time < now:
        #     raise ValidationError(_('Start time cannot be in the past'))

        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValidationError(_("Start time must be earlier than end time"))

        super().clean()

    def save(self, *args, **kwargs):
        """Переопределяем save для автоматической валидации."""
        skip_validation = kwargs.pop("skip_validation", False)

        if not skip_validation:
            self.full_clean()

        # Обновляем статус при сохранении
        if self.pk:  # Только для существующих объектов
            self.update_status()

        super().save(*args, **kwargs)


class MailingAttempt(models.Model):
    """Модель попытки отправки рассылки."""

    class AttemptStatus(models.TextChoices):
        SUCCESS = "success", _("Success")
        FAILURE = "failure", _("Failure")

    mailing = models.ForeignKey(
        Mailing,
        on_delete=models.CASCADE,
        related_name="attempts",
        verbose_name=_("mailing"),
    )

    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name="attempts",
        verbose_name=_("client"),
    )

    attempt_time = models.DateTimeField(_("attempt time"), auto_now_add=True)

    status = models.CharField(_("status"), max_length=20, choices=AttemptStatus.choices)

    server_response = models.TextField(
        _("server response"), blank=True, help_text=_("Email server response")
    )

    class Meta:
        verbose_name = _("mailing attempt")
        verbose_name_plural = _("mailing attempts")
        ordering = ["-attempt_time"]
        indexes = [
            models.Index(fields=["mailing", "status"]),
            models.Index(fields=["attempt_time"]),
        ]

    def __str__(self):
        return f"Attempt {self.id} - {self.get_status_display()} - {self.attempt_time}"
