"""
Утилиты для работы с кешированием.
"""

import logging

from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

logger = logging.getLogger(__name__)


class CacheKeys:
    """Ключи для кеширования."""

    @staticmethod
    def home_stats():
        """Ключ для статистики главной страницы."""
        return "home_stats"

    @staticmethod
    def user_stats(user_id):
        """Ключ для статистики пользователя."""
        return f"user_stats_{user_id}"

    @staticmethod
    def mailing_stats(mailing_id):
        """Ключ для статистики рассылки."""
        return f"mailing_stats_{mailing_id}"

    @staticmethod
    def manager_dashboard():
        """Ключ для панели менеджера."""
        return "manager_dashboard"

    @staticmethod
    def user_mailings(user_id):
        """Ключ для списка рассылок пользователя."""
        return f"user_mailings_{user_id}"

    @staticmethod
    def all_users_list(page=1):
        """Ключ для списка всех пользователей."""
        return f"all_users_list_page_{page}"

    @staticmethod
    def all_mailings_list(page=1):
        """Ключ для списка всех рассылок."""
        return f"all_mailings_list_page_{page}"


def clear_cache_pattern(pattern):
    """
    Очищает кеш по паттерну.

    Args:
        pattern (str): Паттерн для поиска ключей

    Returns:
        int: Количество удаленных ключей
    """
    try:
        # Для django-redis
        from django_redis import get_redis_connection

        redis_client = get_redis_connection("default")

        keys = redis_client.keys(f"*{pattern}*")
        if keys:
            deleted = redis_client.delete(*keys)
            logger.info(f"Cleared cache for pattern '{pattern}': {deleted} keys")
            return deleted
        return 0

    except Exception as e:
        logger.error(f"Error clearing cache pattern '{pattern}': {e}")
        return 0


def cache_stats():
    """Получает статистику кеша."""
    try:
        from django_redis import get_redis_connection

        redis_client = get_redis_connection("default")

        info = redis_client.info()
        stats = {
            "used_memory": info.get("used_memory_human", "N/A"),
            "connected_clients": info.get("connected_clients", 0),
            "total_commands_processed": info.get("total_commands_processed", 0),
            "keys_count": redis_client.dbsize(),
        }

        # Примерные ключи по паттернам
        patterns = {
            "home_stats": len(redis_client.keys("*home_stats*")),
            "user_stats": len(redis_client.keys("*user_stats*")),
            "mailing_stats": len(redis_client.keys("*mailing_stats*")),
        }

        stats["patterns"] = patterns
        return stats

    except Exception as e:
        logger.error(f"Error getting cache stats: {e}")
        return {"error": str(e)}


# Сигналы для инвалидации кеша
@receiver(post_save, sender="mailings.Mailing")
@receiver(post_delete, sender="mailings.Mailing")
def invalidate_mailing_cache(sender, instance, **kwargs):
    """Инвалидирует кеш при изменении рассылок."""
    cache_keys_to_delete = [
        CacheKeys.home_stats(),
        CacheKeys.manager_dashboard(),
        CacheKeys.mailing_stats(instance.id),
        CacheKeys.user_mailings(instance.owner_id),
    ]

    # Также очищаем по паттерну
    clear_cache_pattern("all_mailings_list_page_")

    cache.delete_many(cache_keys_to_delete)
    logger.debug(f"Cache invalidated for mailing {instance.id}")


@receiver(post_save, sender="mailings.Client")
@receiver(post_delete, sender="mailings.Client")
def invalidate_client_cache(sender, instance, **kwargs):
    """Инвалидирует кеш при изменении клиентов."""
    cache.delete(CacheKeys.home_stats())
    logger.debug(f"Cache invalidated for client {instance.id}")


@receiver(post_save, sender="users.User")
@receiver(post_delete, sender="users.User")
def invalidate_user_cache(sender, instance, **kwargs):
    """Инвалидирует кеш при изменении пользователей."""
    cache_keys_to_delete = [
        CacheKeys.home_stats(),
        CacheKeys.manager_dashboard(),
        CacheKeys.user_stats(instance.id),
    ]

    # Очищаем по паттерну
    clear_cache_pattern("all_users_list_page_")

    cache.delete_many(cache_keys_to_delete)
    logger.debug(f"Cache invalidated for user {instance.id}")
