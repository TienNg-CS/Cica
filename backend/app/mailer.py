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


def send_password_changed(to: str, lang: str = "vi") -> None:
    """Security notice after a password change or reset, so an unexpected change gets noticed."""
    if lang == "en":
        send(
            to,
            "Your SkinRoutine password was changed",
            "Hello,\n\n"
            "The password of the SkinRoutine account that uses this email was just changed.\n"
            "If this was you, there is nothing to do.\n"
            "If it was not, reset your password right away with \"Forgot password\" on the sign-in page.\n\n"
            "You can turn these emails off in Account > Security.\n",
        )
    else:
        send(
            to,
            "Mật khẩu SkinRoutine của bạn vừa được đổi",
            "Chào bạn,\n\n"
            "Mật khẩu của tài khoản SkinRoutine dùng email này vừa được thay đổi.\n"
            "Nếu đó là bạn, bạn không cần làm gì thêm.\n"
            "Nếu không phải bạn, hãy đặt lại mật khẩu ngay bằng \"Quên mật khẩu\" ở trang đăng nhập.\n\n"
            "Bạn có thể tắt loại email này trong Tài khoản > Bảo mật.\n",
        )
