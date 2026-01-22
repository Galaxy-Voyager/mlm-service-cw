import time

from django.core.cache import cache
from django.core.management.base import BaseCommand

from mailings.cache_utils import cache_stats, clear_cache_pattern


class Command(BaseCommand):
    help = "Управление кешированием Redis"

    def add_arguments(self, parser):
        parser.add_argument(
            "action",
            choices=["clear", "stats", "test", "warmup"],
            help="Действие: clear, stats, test, warmup",
        )
        parser.add_argument(
            "--pattern",
            type=str,
            help="Паттерн для очистки кеша (используется с clear)",
        )
        parser.add_argument(
            "--all",
            action="store_true",
            help="Очистить весь кеш (используется с clear)",
        )

    def handle(self, *args, **options):
        action = options["action"]

        if action == "clear":
            self.handle_clear(options)
        elif action == "stats":
            self.handle_stats()
        elif action == "test":
            self.handle_test()
        elif action == "warmup":
            self.handle_warmup()

    def handle_clear(self, options):
        """Очистка кеша."""
        if options["all"]:
            cache.clear()
            self.stdout.write(self.style.SUCCESS("Весь кеш очищен"))
        elif options["pattern"]:
            deleted = clear_cache_pattern(options["pattern"])
            self.stdout.write(
                self.style.SUCCESS(
                    f'Очищено ключей по паттерну "{options["pattern"]}": {deleted}'
                )
            )
        else:
            self.stdout.write(
                self.style.WARNING("Укажите --pattern или --all для очистки кеша")
            )

    def handle_stats(self):
        """Показать статистику кеша."""
        stats = cache_stats()

        self.stdout.write(self.style.SUCCESS("Статистика кеша Redis:"))
        self.stdout.write(f"Использовано памяти: {stats.get('used_memory', 'N/A')}")
        self.stdout.write(f"Подключенных клиентов: {stats.get('connected_clients', 0)}")
        self.stdout.write(f"Всего команд: {stats.get('total_commands_processed', 0)}")
        self.stdout.write(f"Всего ключей: {stats.get('keys_count', 0)}")

        if "patterns" in stats:
            self.stdout.write("\nКлючи по паттернам:")
            for pattern, count in stats["patterns"].items():
                self.stdout.write(f"  {pattern}: {count}")

    def handle_test(self):
        """Тестирование кеширования."""
        test_key = "cache_test"
        test_value = {"test": "data", "timestamp": time.time()}

        # Записываем
        cache.set(test_key, test_value, timeout=10)
        self.stdout.write(self.style.SUCCESS(f"Записано в кеш: {test_value}"))

        # Читаем
        cached = cache.get(test_key)
        if cached:
            self.stdout.write(self.style.SUCCESS(f"Прочитано из кеша: {cached}"))
        else:
            self.stdout.write(self.style.ERROR("Не удалось прочитать из кеша"))

        # Удаляем
        cache.delete(test_key)
        self.stdout.write(self.style.SUCCESS("Тестовый ключ удален"))

    def handle_warmup(self):
        """Прогрев кеша."""
        from django.utils import timezone

        from mailings.models import Client, Mailing

        # Прогреваем главную страницу
        from mailings.views import HomeView
        from users.models import User

        view = HomeView()
        view.get_context_data()

        # Прогреваем статистику
        total_mailings = Mailing.objects.count()
        total_clients = Client.objects.count()
        total_users = User.objects.count()

        self.stdout.write(self.style.SUCCESS("Кеш прогрет:"))
        self.stdout.write(f"  Рассылок: {total_mailings}")
        self.stdout.write(f"  Клиентов: {total_clients}")
        self.stdout.write(f"  Пользователей: {total_users}")
