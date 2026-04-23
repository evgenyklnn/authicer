import smtplib
from email.message import EmailMessage
from app.core.config import settings

def send_email(to_email: str, subject: str, body: str, from_email: str = settings.email, password: str = settings.email_password, smtp_host: str = settings.smtp_host, smtp_port: int = settings.smtp_port) -> None:
    """Sends an email using the local MailHog SMTP server """
    
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_email
    msg["To"] = to_email
    msg.set_content(body)

    try:
        with smtplib.SMTP(host=smtp_host, port=smtp_port) as smtp:
            smtp.starttls()
            smtp.login(from_email, password)
            smtp.send_message(msg)
        return True
    except Exception as e:
        print(f"Failed to send email to {to_email}: {e}")
        return False

