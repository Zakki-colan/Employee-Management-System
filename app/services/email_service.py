import logging
import os
import smtplib
from html import escape
from email.message import EmailMessage
from pathlib import Path
from string import Template

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)
TEMPLATE_DIR = Path(__file__).resolve().parents[1] / "templates"


def render_account_created_email(
    username: str,
    email: str,
    role: str,
    password: str,
) -> tuple[str, str]:
    template = Template((TEMPLATE_DIR / "account_created.html").read_text(encoding="utf-8"))
    html_body = template.substitute(
        username=escape(username),
        email=escape(email),
        role=escape(role),
        password=escape(password),
    )
    text_body = (
        f"Hello {username},\n\n"
        "Your Employee Management System account is ready.\n"
        f"Sign-in email: {email}\n"
        f"Role: {role}\n\n"
        f"Password: {password}\n\n"
        "For security, change this password after your first login."
    )
    return text_body, html_body


def render_notification_email(subject: str, body: str) -> str:
    template = Template((TEMPLATE_DIR / "notification.html").read_text(encoding="utf-8"))
    body_html = escape(body).replace("\n", "<br>\n")
    return template.substitute(
        subject=escape(subject),
        body_html=body_html,
    )


def send_account_created_email(
    to_email: str,
    username: str,
    role: str,
    password: str,
) -> bool:
    text_body, html_body = render_account_created_email(
        username=username,
        email=to_email,
        role=role,
        password=password,
    )
    return send_email(
        to_email,
        "Your Employee Management System account is ready",
        text_body,
        html_body=html_body,
    )


def send_email(
    to_email: str,
    subject: str,
    body: str,
    html_body: str | None = None,
) -> bool:
    if not to_email:
        return False

    mail_username = os.getenv("MAIL_USERNAME")
    mail_password = os.getenv("MAIL_PASSWORD", "").replace(" ", "")
    mail_from = os.getenv("MAIL_FROM", mail_username)
    mail_server = os.getenv("MAIL_SERVER")
    mail_port = int(os.getenv("MAIL_PORT", "587"))

    if not mail_username or not mail_password or not mail_server or not mail_from:
        logger.warning("SMTP settings are incomplete; email was not sent")
        return False

    message = EmailMessage()
    message["From"] = mail_from
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)
    message.add_alternative(
        html_body or render_notification_email(subject, body),
        subtype="html",
    )

    try:
        with smtplib.SMTP(mail_server, mail_port, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(mail_username, mail_password)
            server.send_message(message)
        return True
    except (smtplib.SMTPException, OSError) as exc:
        logger.error("Could not send email to %s: %s", to_email, exc)
        return False
