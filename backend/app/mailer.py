"""Outgoing email. Without SMTP settings, messages are written to the server log (development)."""

import logging
import smtplib
from email.message import EmailMessage

from .config import settings

log = logging.getLogger("skincare.mailer")


def send(to: str, subject: str, body: str) -> None:
    if not settings.smtp_host:
        # Development: no mail server configured. Print so the developer can click the link.
        log.warning("SMTP not configured; email to %s\nSubject: %s\n\n%s", to, subject, body)
        print(f"\n--- email to {to} ---\nSubject: {subject}\n\n{body}\n--- end email ---\n", flush=True)
        return
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
            smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        log.exception("Could not send email to %s", to)


def send_password_reset(to: str, link: str, minutes: int, lang: str = "vi") -> None:
    if lang == "en":
        subject = "Reset your SkinRoutine password"
        body = (
            "Hello,\n\n"
            "You (or someone else) asked to reset the password of the SkinRoutine account that uses this email.\n"
            f"Open this link to set a new password (valid for {minutes} minutes):\n\n{link}\n\n"
            "If you did not ask for this, ignore this email; your password stays the same.\n"
        )
    else:
        subject = "Đặt lại mật khẩu SkinRoutine"
        body = (
            "Chào bạn,\n\n"
            "Bạn (hoặc ai đó) vừa yêu cầu đặt lại mật khẩu cho tài khoản SkinRoutine dùng email này.\n"
            f"Mở liên kết sau để đặt mật khẩu mới (hiệu lực trong {minutes} phút):\n\n{link}\n\n"
            "Nếu bạn không yêu cầu, hãy bỏ qua email này; mật khẩu của bạn không thay đổi.\n"
        )
    send(to, subject, body)
