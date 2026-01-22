from django import template

register = template.Library()


@register.filter
def filter_by_status(attempts, status):
    """Фильтрует попытки по статусу."""
    return [a for a in attempts if a.status == status]


@register.filter
def length_filter_by_status(attempts, status):
    """Возвращает количество попыток с определенным статусом."""
    return len([a for a in attempts if a.status == status])
