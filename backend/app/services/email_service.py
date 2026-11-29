import requests

from app.config import BREVO_API_KEY, MAIL_FROM, MAIL_FROM_NAME

BREVO_EMAIL_URL = "https://api.brevo.com/v3/smtp/email"
REQUEST_TIMEOUT_SECONDS = 15


def send_email(to_email: str, subject: str, html_content: str) -> None:
    if not BREVO_API_KEY:
        raise RuntimeError("BREVO_API_KEY is missing")

    response = requests.post(
        BREVO_EMAIL_URL,
        headers={
            "accept": "application/json",
            "api-key": BREVO_API_KEY,
            "content-type": "application/json",
        },
        json={
            "sender": {
                "name": MAIL_FROM_NAME,
                "email": MAIL_FROM,
            },
            "to": [{"email": to_email}],
            "subject": subject,
            "htmlContent": html_content,
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    )

    if response.status_code >= 400:
        raise RuntimeError(f"Brevo email failed: {response.status_code} {response.text}")


def send_password_reset_email(to_email: str, reset_link: str) -> None:
    html = f"""
    <h2>ForestForYou slaptažodžio atkūrimas</h2>
    <p>Gavome prašymą atkurti jūsų slaptažodį.</p>
    <p><a href="{reset_link}">Atkurti slaptažodį</a></p>
    <p>Jeigu šio prašymo nesiuntėte, ignoruokite šį laišką.</p>
    """

    send_email(
        to_email=to_email,
        subject="ForestForYou slaptažodžio atkūrimas",
        html_content=html,
    )
