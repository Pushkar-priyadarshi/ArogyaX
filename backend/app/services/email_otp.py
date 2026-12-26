"""Email OTP generation, HMAC verification, and Gmail SMTP delivery."""

import hashlib
import hmac
import html
import secrets
import smtplib
import ssl
from email.message import EmailMessage

from flask import current_app


def is_smtp_configured():
    cfg = current_app.config
    return bool(cfg.get("SMTP_HOST") and cfg.get("SMTP_USER") and cfg.get("SMTP_PASSWORD"))


def generate_otp_code():
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(challenge_id, code):
    secret = (current_app.config.get("SECRET_KEY") or "").encode("utf-8")
    payload = f"{challenge_id}:{str(code).strip()}".encode("utf-8")
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


def verify_otp_hash(challenge_id, code, expected_hash):
    candidate = hash_otp(challenge_id, code)
    return hmac.compare_digest(candidate, expected_hash or "")


def mask_email(email):
    email = (email or "").strip()
    if "@" not in email:
        return email
    local, domain = email.split("@", 1)
    if len(local) <= 2:
        masked_local = local[0] + "*" * max(1, len(local) - 1)
    else:
        masked_local = local[0] + "*" * min(5, len(local) - 2) + local[-1]
    return f"{masked_local}@{domain}"


def send_otp_email(to_email, full_name, code, expires_minutes=10):
    """Send a 6-digit login OTP email via SMTP (or registered test hook). Returns (ok, error)."""
    custom_sender = current_app.extensions.get("otp_sender")
    if callable(custom_sender):
        return custom_sender(to_email=to_email, full_name=full_name, code=code, expires_minutes=expires_minutes)

    if not is_smtp_configured():
        return False, (
            "Gmail SMTP is not configured. Set SMTP_USER and SMTP_PASSWORD (Gmail App Password) in backend/.env."
        )

    cfg = current_app.config
    host = cfg["SMTP_HOST"]
    port = int(cfg["SMTP_PORT"])
    smtp_user = cfg["SMTP_USER"]
    smtp_pass = cfg["SMTP_PASSWORD"]
    sender = cfg.get("SMTP_FROM") or f"ArogyaX <{smtp_user}>"
    display_name = (full_name or "there").strip()
    safe_name = html.escape(display_name)

    msg = EmailMessage()
    msg["Subject"] = f"ArogyaX Sign-In Verification Code: {code}"
    msg["From"] = sender
    msg["To"] = to_email
    msg.set_content(
        f"Hi {display_name},\n\n"
        f"Your ArogyaX verification code is: {code}\n\n"
        f"This code expires in {expires_minutes} minutes. "
        "If you did not try to sign in with Google, you can safely ignore this email.\n\n"
        "— ArogyaX Security"
    )
    msg.add_alternative(
        f"""
        <div style="font-family:Inter,Arial,sans-serif;max-width:480px;margin:auto;padding:24px;border:1px solid #d9e6e0;border-radius:12px;">
          <h2 style="margin:0 0 8px;color:#0b6e4f;">ArogyaX Sign-In Verification</h2>
          <p style="color:#334155;font-size:14px;">Hi {safe_name},</p>
          <p style="color:#334155;font-size:14px;">Enter this 6-digit verification code to complete your Google sign-in:</p>
          <div style="font-size:30px;font-weight:800;letter-spacing:6px;text-align:center;padding:14px 18px;margin:16px 0;background:#f0f9f5;color:#071a15;border-radius:10px;">
            {code}
          </div>
          <p style="color:#64748b;font-size:12px;">Expires in {expires_minutes} minutes. Never share this code with anyone.</p>
        </div>
        """,
        subtype="html",
    )

    try:
        context = ssl.create_default_context()
        if port == 465:
            with smtplib.SMTP_SSL(host, port, context=context, timeout=15) as server:
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=15) as server:
                server.starttls(context=context)
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        return True, ""
    except Exception as exc:  # noqa: BLE001
        current_app.logger.warning("SMTP OTP send failed: %s", exc)
        return False, f"Could not send OTP email via SMTP: {str(exc)[:180]}"
