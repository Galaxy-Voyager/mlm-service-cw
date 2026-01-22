import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone
from django.utils.html import strip_tags

from .models import Client, Mailing, MailingAttempt

logger = logging.getLogger(__name__)


class MailingService:
    """Сервис для отправки рассылок."""

    @staticmethod
    def send_mailing(mailing_id, user_id=None):
        """Отправляет рассылку по ID."""
        try:
            mailing = Mailing.objects.get(id=mailing_id)

            # Проверяем, что рассылка принадлежит пользователю (если передан user_id)
            if user_id and mailing.owner_id != user_id:
                logger.error(f"User {user_id} is not owner of mailing {mailing_id}")
                return False, "Доступ запрещен"

            # Обновляем статус рассылки
            mailing.update_status()

            # Проверяем время отправки
            now = timezone.now()
            if now < mailing.start_time:
                return False, f"Рассылка начнется {mailing.start_time}"

            if now > mailing.end_time:
                return False, f"Рассылка завершена {mailing.end_time}"

            # Получаем всех получателей
            recipients = mailing.recipients.all()
            if not recipients:
                return False, "Нет получателей для рассылки"

            # В демо-режиме имитируем отправку
            if getattr(settings, "EMAIL_DEMO_MODE", False):
                return MailingService._send_email_demo(mailing, recipients)

            # Реальная отправка
            success_count = 0
            failure_count = 0

            for client in recipients:
                success = MailingService._send_email_to_client(mailing, client)

                if success:
                    success_count += 1
                else:
                    failure_count += 1

            # Обновляем статус рассылки если она завершена
            if now >= mailing.end_time:
                mailing.status = Mailing.Status.COMPLETED
                mailing.save(update_fields=["status"])

            message = f"Отправлено: {success_count} успешно, {failure_count} с ошибками"
            return True, message

        except Mailing.DoesNotExist:
            logger.error(f"Mailing {mailing_id} not found")
            return False, "Рассылка не найдена"
        except Exception as e:
            logger.error(f"Error sending mailing {mailing_id}: {str(e)}")
            return False, f"Ошибка: {str(e)}"

    @staticmethod
    def _send_email_demo(mailing, recipients):
        """Имитация отправки email в демо-режиме."""
        success_count = 0
        failure_count = 0

        for client in recipients:
            try:
                # В демо-режиме всегда успешно
                MailingAttempt.objects.create(
                    mailing=mailing,
                    client=client,
                    status=MailingAttempt.AttemptStatus.SUCCESS,
                    server_response="ДЕМО: Email успешно отправлен (режим тестирования)",
                )
                success_count += 1

                # Логируем в консоль для наглядности
                print(f"\n{'=' * 60}")
                print(f"ДЕМО РЕЖИМ: Отправка email")
                print(f"{'=' * 60}")
                print(f"Кому: {client.email}")
                print(f"Тема: {mailing.message.subject}")
                print(f"Сообщение: {mailing.message.body[:100]}...")
                print(f"{'=' * 60}\n")

            except Exception as e:
                MailingAttempt.objects.create(
                    mailing=mailing,
                    client=client,
                    status=MailingAttempt.AttemptStatus.FAILURE,
                    server_response=f"ДЕМО: Ошибка: {str(e)}",
                )
                failure_count += 1

        # Обновляем статус рассылки если она завершена
        now = timezone.now()
        if now >= mailing.end_time:
            mailing.status = Mailing.Status.COMPLETED
            mailing.save(update_fields=["status"])

        message = f"ДЕМО РЕЖИМ: Отправлено: {success_count} успешно, {failure_count} с ошибками"
        return True, message

    @staticmethod
    def _send_email_to_client(mailing, client):
        """Отправляет email одному клиенту."""
        try:
            # Подготавливаем содержимое письма
            subject = mailing.message.subject
            html_message = mailing.message.body
            plain_message = strip_tags(html_message)

            # Отправляем email
            send_mail(
                subject=subject,
                message=plain_message,
                html_message=html_message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[client.email],
                fail_silently=False,
            )

            # Логируем успешную попытку
            MailingAttempt.objects.create(
                mailing=mailing,
                client=client,
                status=MailingAttempt.AttemptStatus.SUCCESS,
                server_response="Email sent successfully",
            )

            logger.info(f"Email sent to {client.email} for mailing {mailing.id}")
            return True

        except Exception as e:
            # Логируем неудачную попытку
            error_message = str(e)
            MailingAttempt.objects.create(
                mailing=mailing,
                client=client,
                status=MailingAttempt.AttemptStatus.FAILURE,
                server_response=error_message,
            )

            logger.error(f"Failed to send email to {client.email}: {error_message}")
            return False

    @staticmethod
    def send_test_email(
        email, subject="Тестовое письмо", message="Это тестовое письмо"
    ):
        """Отправляет тестовое письмо для проверки настроек."""
        try:
            # В демо-режиме имитируем отправку
            if getattr(settings, "EMAIL_DEMO_MODE", False):
                print(f"\n{'=' * 60}")
                print(f"ДЕМО РЕЖИМ: Тестовое письмо")
                print(f"{'=' * 60}")
                print(f"Кому: {email}")
                print(f"Тема: {subject}")
                print(f"Сообщение: {message}")
                print(f"{'=' * 60}\n")
                return True, "ДЕМО: Тестовое письмо отправлено успешно"

            # Реальная отправка
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
            return True, "Тестовое письмо отправлено успешно"
        except Exception as e:
            return False, f"Ошибка отправки: {str(e)}"


def check_and_send_mailings():
    """Проверяет и отправляет рассылки, которые должны быть отправлены сейчас."""
    now = timezone.now()

    # Находим рассылки, которые должны быть активны сейчас
    mailings_to_send = Mailing.objects.filter(
        start_time__lte=now, end_time__gte=now, status=Mailing.Status.STARTED
    )

    results = []
    for mailing in mailings_to_send:
        success, message = MailingService.send_mailing(mailing.id)
        results.append(
            {"mailing_id": mailing.id, "success": success, "message": message}
        )

    return results
