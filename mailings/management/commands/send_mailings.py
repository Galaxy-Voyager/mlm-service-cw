from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from mailings.models import Mailing
from mailings.services import check_and_send_mailings


class Command(BaseCommand):
    help = "Отправляет рассылки, которые должны быть отправлены сейчас"

    def add_arguments(self, parser):
        parser.add_argument(
            "--mailing-id", type=int, help="ID конкретной рассылки для отправки"
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Принудительная отправка (игнорирует время)",
        )
        parser.add_argument(
            "--demo", action="store_true", help="Демо-режим (имитация отправки)"
        )

    def handle(self, *args, **options):
        mailing_id = options.get("mailing_id")
        force = options.get("force")
        demo = options.get("demo")

        if demo or getattr(settings, "EMAIL_DEMO_MODE", False):
            self.stdout.write(
                self.style.WARNING("РЕЖИМ ДЕМОНСТРАЦИИ: имитация отправки email")
            )

        if mailing_id:
            # Отправляем конкретную рассылку
            try:
                mailing = Mailing.objects.get(id=mailing_id)

                if force or (mailing.start_time <= timezone.now() <= mailing.end_time):
                    from mailings.services import MailingService

                    success, message = MailingService.send_mailing(mailing_id)

                    if success:
                        self.stdout.write(
                            self.style.SUCCESS(
                                f"Рассылка {mailing_id} отправлена: {message}"
                            )
                        )
                    else:
                        self.stdout.write(
                            self.style.ERROR(
                                f"Ошибка отправки рассылки {mailing_id}: {message}"
                            )
                        )
                else:
                    self.stdout.write(
                        self.style.WARNING(
                            f"Рассылка {mailing_id} не в активном периоде "
                            f"({mailing.start_time} - {mailing.end_time})"
                        )
                    )

            except Mailing.DoesNotExist:
                self.stdout.write(
                    self.style.ERROR(f"Рассылка с ID {mailing_id} не найдена")
                )
        else:
            # Отправляем все рассылки, которые должны быть отправлены сейчас
            results = check_and_send_mailings()

            if results:
                for result in results:
                    if result["success"]:
                        self.stdout.write(
                            self.style.SUCCESS(
                                f"Рассылка {result['mailing_id']}: {result['message']}"
                            )
                        )
                    else:
                        self.stdout.write(
                            self.style.ERROR(
                                f"Рассылка {result['mailing_id']}: {result['message']}"
                            )
                        )
            else:
                self.stdout.write(
                    self.style.SUCCESS("Нет рассылок для отправки в данный момент")
                )
