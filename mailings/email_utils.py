"""
Утилиты для работы с email и кодировками.
"""

import logging
from email.header import Header
from email.utils import formataddr

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

logger = logging.getLogger(__name__)


def send_email_with_encoding(subject, body, from_email, to_emails, html_body=None):
    """
    Отправляет email с правильной кодировкой для кириллицы.

    Args:
        subject (str): Тема письма
        body (str): Текст письма
        from_email (str): Email отправителя
        to_emails (list): Список email получателей
        html_body (str, optional): HTML версия письма

    Returns:
        bool: True если отправлено успешно, False в случае ошибки
    """
    try:
        # Кодируем тему для поддержки кириллицы
        encoded_subject = Header(subject, "utf-8").encode()

        # Создаем email сообщение
        email = EmailMultiAlternatives(
            subject=encoded_subject,
            body=body,
            from_email=from_email,
            to=to_emails,
        )

        # Добавляем HTML альтернативу если есть
        if html_body:
            email.attach_alternative(html_body, "text/html")

        # Отправляем email
        email.send(fail_silently=False)

        logger.info(f"Email sent successfully to {to_emails}")
        return True

    except Exception as e:
        logger.error(f"Failed to send email: {str(e)}")
        return False


def safe_send_mail(
    subject, message, from_email, recipient_list, html_message=None, fail_silently=False
):
    """
    Безопасная обертка вокруг send_mail с обработкой кодировки.
    """
    from django.core.mail import send_mail as django_send_mail

    try:
        # Для Windows: конвертируем строки в правильную кодировку
        if isinstance(subject, str):
            # Кодируем тему
            subject = str(subject)

        if isinstance(message, str):
            message = str(message)

        if html_message and isinstance(html_message, str):
            html_message = str(html_message)

        # Отправляем email
        return django_send_mail(
            subject=subject,
            message=message,
            from_email=from_email,
            recipient_list=recipient_list,
            html_message=html_message,
            fail_silently=fail_silently,
        )

    except UnicodeEncodeError as e:
        logger.error(f"Unicode encode error: {e}")

        # Пробуем альтернативный метод
        try:
            encoded_subject = subject.encode("utf-8").decode("ascii", "ignore")
            encoded_message = message.encode("utf-8").decode("ascii", "ignore")

            return django_send_mail(
                subject=encoded_subject,
                message=encoded_message,
                from_email=from_email,
                recipient_list=recipient_list,
                html_message=html_message,
                fail_silently=fail_silently,
            )
        except Exception as e2:
            logger.error(f"Alternative method also failed: {e2}")

            if not fail_silently:
                raise
            return 0
