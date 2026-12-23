import smtplib
from email.message import EmailMessage
import requests
from config import Config


def is_smtp_configured() -> bool:
    return bool(Config.MAIL_SERVER and Config.MAIL_USERNAME and Config.MAIL_PASSWORD)


def is_brevo_configured() -> bool:
    return bool(Config.BREVO_API_KEY and Config.BREVO_SENDER_EMAIL)


def is_resend_configured() -> bool:
    return bool(Config.RESEND_API_KEY)


def send_otp_email(to_email: str, otp_code: str, purpose: str, recipient_name: str = "Collector") -> dict:
    """Send an OTP email via Resend API, SMTP, or dev-console fallback (dev only)."""
    subject_map = {
        "signup": "SouthMoon — Verify your email address",
        "reset_password": "SouthMoon — Password reset code",
    }
    heading_map = {
        "signup": "Verify your SouthMoon account",
        "reset_password": "Reset your SouthMoon password",
    }
    subject = subject_map.get(purpose, "SouthMoon — Verification code")
    heading = heading_map.get(purpose, "Your verification code")

    text_body = (
        f"Hi {recipient_name},\n\n"
        f"{heading}\n"
        f"Your one-time verification code is: {otp_code}\n\n"
        f"This code expires in {Config.OTP_EXPIRY_MINUTES} minutes. "
        f"Do not share it with anyone.\n\n"
        f"— SouthMoon Hot Wheels Store"
    )

    html_body = f"""
    <div style="font-family: Arial, sans-serif; max-width: 520px; margin: 0 auto; background: #0f172a; color: #f8fafc; padding: 32px; border-radius: 12px;">
      <div style="font-size: 20px; font-weight: 800; letter-spacing: 0.08em; color: #f97316; margin-bottom: 8px;">SOUTHMOON</div>
      <h2 style="margin: 0 0 12px; color: #ffffff;">{heading}</h2>
      <p style="color: #cbd5e1; line-height: 1.5;">Hi {recipient_name}, use the one-time code below to continue:</p>
      <div style="font-size: 32px; font-weight: 800; letter-spacing: 8px; text-align: center; background: #1e293b; color: #facc15; padding: 18px; border-radius: 10px; margin: 20px 0;">{otp_code}</div>
      <p style="color: #94a3b8; font-size: 13px;">This code expires in {Config.OTP_EXPIRY_MINUTES} minutes and can only be used once. If you didn't request this, you can safely ignore this email.</p>
    </div>
    """

    # 1. Resend HTTPS API (port 443 — works on networks that block SMTP ports 587/465)
    if is_resend_configured():
        try:
            resp = requests.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {Config.RESEND_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": Config.RESEND_FROM,
                    "to": [to_email],
                    "subject": subject,
                    "text": text_body,
                    "html": html_body,
                },
                timeout=15,
            )
            if 200 <= resp.status_code < 300:
                return {"sent": True, "mode": "resend"}
            try:
                err_detail = resp.json().get("message") or resp.text
            except Exception:
                err_detail = resp.text
            print(f"[RESEND ERROR] status={resp.status_code} detail={err_detail}", flush=True)
            return {
                "sent": False,
                "mode": "resend_error",
                "error": f"Resend API error ({resp.status_code}): {err_detail}",
            }
        except Exception as exc:
            print(f"[RESEND EXCEPTION] {exc}", flush=True)
            return {"sent": False, "mode": "resend_error", "error": "Could not reach Resend email API."}

    # 2. Brevo HTTPS API (port 443 — optional alternative)
    if is_brevo_configured():
        try:
            resp = requests.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={
                    "api-key": Config.BREVO_API_KEY,
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json={
                    "sender": {
                        "name": Config.BREVO_SENDER_NAME,
                        "email": Config.BREVO_SENDER_EMAIL,
                    },
                    "to": [{"email": to_email, "name": recipient_name}],
                    "subject": subject,
                    "textContent": text_body,
                    "htmlContent": html_body,
                },
                timeout=15,
            )
            if 200 <= resp.status_code < 300:
                return {"sent": True, "mode": "brevo"}
            try:
                err_detail = resp.json().get("message") or resp.text
            except Exception:
                err_detail = resp.text
            print(f"[BREVO ERROR] status={resp.status_code} detail={err_detail}", flush=True)
            return {
                "sent": False,
                "mode": "brevo_error",
                "error": f"Brevo API error ({resp.status_code}): {err_detail}",
            }
        except Exception as exc:
            print(f"[BREVO EXCEPTION] {exc}", flush=True)
            return {"sent": False, "mode": "brevo_error", "error": "Could not reach Brevo email API."}

    # 3. SMTP (Gmail App Password or transactional SMTP)
    if is_smtp_configured():
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = Config.MAIL_FROM
        msg["To"] = to_email
        msg.set_content(text_body)
        msg.add_alternative(html_body, subtype="html")

        try:
            with smtplib.SMTP(Config.MAIL_SERVER, Config.MAIL_PORT, timeout=15) as server:
                if Config.MAIL_USE_TLS:
                    server.starttls()
                server.login(Config.MAIL_USERNAME, Config.MAIL_PASSWORD)
                server.send_message(msg)
            return {"sent": True, "mode": "smtp"}
        except Exception as exc:
            print(f"[SMTP ERROR] {exc}", flush=True)
            return {"sent": False, "mode": "smtp_error", "error": f"SMTP error: {exc}"}

    # 3. Dev-only console fallback
    if Config.DEV_EMAIL_TO_CONSOLE:
        print(f"[DEV EMAIL] To={to_email} | Purpose={purpose} | OTP={otp_code}", flush=True)
        return {"sent": True, "mode": "dev_console"}

    return {
        "sent": False,
        "mode": "unconfigured",
        "error": "No email provider configured. Set RESEND_API_KEY or MAIL_USERNAME/MAIL_PASSWORD in backend/.env.",
    }
