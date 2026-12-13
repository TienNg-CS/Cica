"""Outgoing email, through the first one configured: the Resend, Brevo or Mailjet HTTP API, SMTP.
With none, messages are written to the server log (development). The HTTP APIs work on hosts that
block SMTP ports, such as Render's free plan."""

import logging
import smtplib
from email.message import EmailMessage
from email.utils import parseaddr

import httpx

from .config import settings

log = logging.getLogger("skincare.mailer")

BREVO_URL = "https://api.brevo.com/v3/smtp/email"


def _send_brevo(to: str, subject: str, body: str, client: httpx.Client | None = None) -> None:
    name, address = parseaddr(settings.smtp_from)
    sender = {"email": address, **({"name": name} if name else {})}
    payload = {"sender": sender, "to": [{"email": to}], "subject": subject, "textContent": body}
    headers = {"api-key": settings.brevo_api_key, "accept": "application/json"}
    try:
        http = client or httpx
        resp = http.post(BREVO_URL, json=payload, headers=headers, timeout=15)
        if resp.status_code >= 300:
            # Brevo explains the problem in the body (unverified sender, bad key, ...). Never log the key.
            log.error("Brevo refused email to %s: HTTP %s %s", to, resp.status_code, resp.text[:300])
    except httpx.HTTPError:
        log.exception("Could not send email to %s through Brevo", to)


RESEND_URL = "https://api.resend.com/emails"


def _send_resend(to: str, subject: str, body: str) -> None:
    payload = {"from": settings.smtp_from, "to": [to], "subject": subject, "text": body}
    headers = {"Authorization": f"Bearer {settings.resend_api_key}"}
    try:
        resp = httpx.post(RESEND_URL, json=payload, headers=headers, timeout=15)
        if resp.status_code >= 300:
            # Resend explains the problem in the body (domain not verified, bad key, ...).
            log.error("Resend refused email to %s: HTTP %s %s", to, resp.status_code, resp.text[:300])
    except httpx.HTTPError:
        log.exception("Could not send email to %s through Resend", to)


MAILJET_URL = "https://api.mailjet.com/v3.1/send"


def _send_mailjet(to: str, subject: str, body: str) -> None:
    name, address = parseaddr(settings.smtp_from)
    sender = {"Email": address, **({"Name": name} if name else {})}
    payload = {"Messages": [{"From": sender, "To": [{"Email": to}], "Subject": subject, "TextPart": body}]}
    try:
        resp = httpx.post(
            MAILJET_URL,
            json=payload,
            auth=(settings.mailjet_api_key, settings.mailjet_secret_key),
            timeout=15,
        )
        status = ""
        if resp.status_code < 300:
            try:
                status = resp.json()["Messages"][0]["Status"]
            except (ValueError, KeyError, IndexError, TypeError):
                status = ""
        if resp.status_code >= 300 or status != "success":
            # Mailjet explains the problem in the body (sender not validated, bad keys, ...).
            log.error("Mailjet refused email to %s: HTTP %s %s", to, resp.status_code, resp.text[:300])
    except httpx.HTTPError:
        log.exception("Could not send email to %s through Mailjet", to)


def send(to: str, subject: str, body: str) -> None:
    if settings.resend_api_key:
        _send_resend(to, subject, body)
        return
    if settings.brevo_api_key:
        _send_brevo(to, subject, body)
        return
    if settings.mailjet_api_key and settings.mailjet_secret_key:
        _send_mailjet(to, subject, body)
        return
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


def send_register_verification(to: str, code: str, minutes: int, lang: str = "vi") -> None:
    """Send a 6-digit code to verify ownership of the email address on sign-up."""
    if lang == "en":
        subject = f"Your SkinRoutine verification code: {code}"
        body = (
            "Hello,\n\n"
            "Thanks for creating a SkinRoutine account.\n"
            f"Enter this verification code to confirm your email (valid for {minutes} minutes):\n\n"
            f"    {code}\n\n"
            "If you did not sign up for SkinRoutine, you can safely ignore this email.\n"
        )
    else:
        subject = f"Mã xác minh SkinRoutine của bạn: {code}"
        body = (
            "Chào bạn,\n\n"
            "Cảm ơn bạn đã đăng ký tài khoản SkinRoutine.\n"
            f"Nhập mã xác minh sau để kích hoạt tài khoản (hiệu lực trong {minutes} phút):\n\n"
            f"    {code}\n\n"
            "Nếu bạn không đăng ký tài khoản này, hãy bỏ qua email này.\n"
        )
    send(to, subject, body)


def send_password_change_code(to: str, code: str, minutes: int, lang: str = "vi") -> None:
    """Send a 6-digit code to confirm a password change from account settings."""
    if lang == "en":
        subject = f"Confirm your SkinRoutine password change: {code}"
        body = (
            "Hello,\n\n"
            "You requested to change the password for your SkinRoutine account.\n"
            f"Enter this verification code to confirm the change (valid for {minutes} minutes):\n\n"
            f"    {code}\n\n"
            "If you did not request this change, ignore this email and check your signed-in devices.\n"
        )
    else:
        subject = f"Mã xác nhận đổi mật khẩu SkinRoutine: {code}"
        body = (
            "Chào bạn,\n\n"
            "Bạn vừa yêu cầu thay đổi mật khẩu cho tài khoản SkinRoutine.\n"
            f"Nhập mã xác minh sau để xác nhận đổi mật khẩu (hiệu lực trong {minutes} phút):\n\n"
            f"    {code}\n\n"
            "Nếu bạn không yêu cầu thay đổi này, hãy bỏ qua email này và kiểm tra các thiết bị đang đăng nhập.\n"
        )
    send(to, subject, body)

