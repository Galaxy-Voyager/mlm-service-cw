from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand

from mailings.models import Client, Mailing, Message
from users.models import User


class Command(BaseCommand):
    help = 'Создает группу "Менеджеры" с необходимыми правами'

    def handle(self, *args, **options):
        # Создаем или получаем группу
        group, created = Group.objects.get_or_create(name="Менеджеры")

        if created:
            self.stdout.write(self.style.SUCCESS('Группа "Менеджеры" создана'))
        else:
            self.stdout.write(self.style.WARNING('Группа "Менеджеры" уже существует'))

        # Добавляем права для моделей mailings
        mailings_permissions = [
            "can_view_all_clients",
            "can_view_all_messages",
            "can_view_all_mailings",
            "can_disable_mailing",
        ]

        # Добавляем права для пользователей
        users_permissions = [
            "can_block_user",
            "can_view_all_mailings",
            "can_disable_mailing",
        ]

        # Получаем все разрешения для моделей
        all_permissions = []

        # Права из mailings моделей
        for model in [Client, Message, Mailing]:
            content_type = ContentType.objects.get_for_model(model)
            permissions = Permission.objects.filter(
                content_type=content_type, codename__in=mailings_permissions
            )
            all_permissions.extend(permissions)

        # Права из users модели
        user_content_type = ContentType.objects.get_for_model(User)
        user_permissions = Permission.objects.filter(
            content_type=user_content_type, codename__in=users_permissions
        )
        all_permissions.extend(user_permissions)

        # Добавляем права в группу
        group.permissions.set(all_permissions)

        self.stdout.write(
            self.style.SUCCESS(
                f'Добавлено {len(all_permissions)} прав в группу "Менеджеры"'
            )
        )

        # Создаем тестового менеджера
        if not User.objects.filter(email="manager@example.com").exists():
            manager = User.objects.create_user(
                email="manager@example.com",
                password="manager123",
                first_name="Manager",
                last_name="User",
                phone="+79999999998",
                country="Russia",
                is_staff=True,
            )
            manager.groups.add(group)
            self.stdout.write(
                self.style.SUCCESS(
                    "Создан тестовый менеджер: manager@example.com / manager123"
                )
            )
