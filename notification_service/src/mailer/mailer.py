import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import config

logger = logging.getLogger(__name__)


class Mailer:

    def send(self, subject: str, body: str) -> None:
        if not config.ADMIN_EMAILS:
            logger.warning("Nessuna email admin configurata, invio saltato.")
            return

        for recipient in config.ADMIN_EMAILS:
            try:
                msg = MIMEMultipart()
                msg["From"] = config.SMTP_FROM
                msg["To"] = recipient
                msg["Subject"] = subject
                msg.attach(MIMEText(body, "plain"))

                with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT) as smtp:
                    smtp.ehlo()
                    smtp.starttls()
                    smtp.login(config.SMTP_USER, config.SMTP_PASSWORD)
                    smtp.sendmail(config.SMTP_FROM, recipient, msg.as_string())

                logger.info(f"Email inviata a {recipient}: {subject}")
            except Exception as e:
                logger.error(f"Errore invio email a {recipient}: {e}")
