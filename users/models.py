from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils.translation import gettext_lazy as _


class UserManager(BaseUserManager):
    """Кастомный менеджер для модели User с email в качестве username."""

    def create_user(self, email, password=None, **extra_fields):
        """Создает и возвращает пользователя с email и паролем."""
        if not email:
            raise ValueError(_("The Email field must be set"))

        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        """Создает и возвращает суперпользователя."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError(_("Superuser must have is_staff=True."))
        if extra_fields.get("is_superuser") is not True:
            raise ValueError(_("Superuser must have is_superuser=True."))

        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    """Кастомная модель пользователя с email в качестве username."""

    # Убираем поле username, используем email вместо него
    username = None
    email = models.EmailField(
        _("email address"),
        unique=True,
    )

    # Дополнительные поля
    avatar = models.ImageField(
        _("avatar"),
        upload_to="avatars/",
        blank=True,
        null=True,
        help_text=_("User profile picture"),
    )

    phone = models.CharField(
        _("phone number"), max_length=20, blank=True, help_text=_("User phone number")
    )

    country = models.CharField(
        _("country"), max_length=100, blank=True, help_text=_("User country")
    )

    # Статус блокировки для менеджеров
    is_blocked = models.BooleanField(
        _("blocked"),
        default=False,
        help_text=_("Designates whether the user is blocked by manager"),
    )

    # Меняем поле для авторизации на email
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []  # Убрали 'email' так как он теперь USERNAME_FIELD

    objects = UserManager()

    class Meta:
        verbose_name = _("user")
        verbose_name_plural = _("users")
        permissions = [
            ("can_block_user", "Can block users"),
            ("can_view_all_mailings", "Can view all mailings"),
            ("can_disable_mailing", "Can disable mailing"),
        ]

    def __str__(self):
        return self.email

    @property
    def full_name(self):
        """Возвращает полное имя пользователя."""
        return f"{self.first_name} {self.last_name}".strip() or self.email
