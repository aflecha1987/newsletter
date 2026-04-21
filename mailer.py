"""
Envía el newsletter por SMTP.
Compatible con Gmail (app password), Brevo, Mailchimp Transactional (Mandrill), etc.
"""
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from config import SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, EMAIL_FROM, EMAIL_TO
from database import get_newsletter, mark_newsletter_sent
import logging

log = logging.getLogger(__name__)


def send_newsletter(nl_id: int, recipients: list[str] = None) -> bool:
    nl, articles = get_newsletter(nl_id)
    if not nl:
        log.error("Newsletter %d no encontrado.", nl_id)
        return False

    html = nl["html_content"]
    if not html:
        log.error("Newsletter %d sin HTML generado. Ejecuta render primero.", nl_id)
        return False

    to_list = recipients or EMAIL_TO
    if not to_list:
        log.error("No hay destinatarios configurados.")
        return False

    msg = MIMEMultipart("alternative")
    msg["Subject"] = nl["subject"] or "China Semana"
    msg["From"] = EMAIL_FROM
    msg["To"] = ", ".join(to_list)
    msg.attach(MIMEText(html, "html", "utf-8"))

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.sendmail(EMAIL_FROM, to_list, msg.as_string())
        mark_newsletter_sent(nl_id)
        log.info("Newsletter %d enviado a %d destinatarios.", nl_id, len(to_list))
        return True
    except Exception as e:
        log.error("Error enviando newsletter %d: %s", nl_id, e)
        return False
