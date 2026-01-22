"""
Кастомный email бэкенд для обработки кодировки.
"""

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from django.core.mail.backends.smtp import EmailBackend as SMTPBackend


class FixedEncodingSMTPBackend(SMTPBackend):
    """
    SMTP бэкенд с фиксом для кодировки кириллицы.
    """

    def send_messages(self, email_messages):
        """Отправляет сообщения с фиксом кодировки."""
        if not email_messages:
            return

        with self._lock:
            new_connection_created = self.open()
            if not self.connection or new_connection_created is None:
                return

        num_sent = 0
        try:
            for message in email_messages:
                # Создаем сообщение вручную для контроля кодировки
                msg = MIMEMultipart("alternative")
                msg["Subject"] = message.subject
                msg["From"] = message.from_email
                msg["To"] = ", ".join(message.to)

                if message.cc:
                    msg["Cc"] = ", ".join(message.cc)
                if message.bcc:
                    msg["Bcc"] = ", ".join(message.bcc)
                if message.reply_to:
                    msg["Reply-To"] = ", ".join(message.reply_to)

                # Текстовое содержимое
                text_part = MIMEText(message.body, "plain", "utf-8")
                msg.attach(text_part)

                # HTML содержимое если есть
                for alternative in message.alternatives:
                    if alternative[1] == "text/html":
                        html_part = MIMEText(alternative[0], "html", "utf-8")
                        msg.attach(html_part)
                        break

                # Отправляем
                self.connection.sendmail(
                    message.from_email,
                    message.to + (message.cc or []) + (message.bcc or []),
                    msg.as_string(),
                )
                num_sent += 1

        except Exception:
            if not self.fail_silently:
                raise
        finally:
            if new_connection_created:
                self.close()

        return num_sent
