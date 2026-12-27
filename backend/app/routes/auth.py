"""Authentication: register, login, logout, Google OAuth + Gmail OTP, dev reset."""

import json
import os
import secrets
import urllib.error
import urllib.parse
import urllib.request
from datetime import timedelta

from flask import Blueprint, current_app, jsonify, redirect, request
from flask_jwt_extended import (
    create_access_token,
    get_jwt_identity,
    jwt_required,
    set_access_cookies,
    unset_access_cookies,
)
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import func, or_, select

from ..extensions import db, limiter
from ..models import EmailOtpChallenge, User, utcnow
from ..services.alerts import notify
from ..services.email_otp import (
    generate_otp_code,
    hash_otp,
    is_smtp_configured,
    mask_email,
    send_otp_email,
    verify_otp_hash,
)
from ..utils.security import hash_password, make_human_user_id, new_id, verify_password
from ..utils.validation import validate_registration

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

ACCOUNT_PREFIX = {"INDIVIDUAL": "USR", "ORGANISATION": "ORG", "NGO": "NGO"}
OAUTH_STATE_COOKIE = "arogyax_oauth_state"
OTP_CHALLENGE_COOKIE = "arogyax_otp_challenge"
RESEND_COOLDOWN_SECONDS = 30


def _auth_limit():
    return current_app.config["RATELIMIT_AUTH"]


def _serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="arogyax-google-auth")


def _set_signed_cookie(response, name, payload, max_age=600):
    token = _serializer().dumps(payload)
    response.set_cookie(
        name,
        token,
        max_age=max_age,
        httponly=True,
        samesite="Lax",
        secure=bool(current_app.config.get("JWT_COOKIE_SECURE")),
        path="/",
    )


def _read_signed_cookie(name, max_age=600):
    raw = request.cookies.get(name)
    if not raw:
        return None
    try:
        return _serializer().loads(raw, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None


def _google_redirect_uri():
    configured = (current_app.config.get("GOOGLE_REDIRECT_URI") or "").strip()
    if configured:
        return configured
    return request.url_root.rstrip("/") + "/api/auth/google/callback"


def _google_configured():
    cfg = current_app.config
    return bool(cfg.get("GOOGLE_CLIENT_ID") and cfg.get("GOOGLE_CLIENT_SECRET"))


def _smtp_ready():
    return is_smtp_configured() or callable(current_app.extensions.get("otp_sender"))


def _login_redirect(portal="recipient", **params):
    query = urllib.parse.urlencode({k: v for k, v in {"portal": portal, **params}.items() if v is not None and v != ""})
    return redirect(f"/login.html?{query}" if query else "/login.html")


def _issue_response(user, status=200, extra=None):
    token = create_access_token(identity=user.id, additional_claims={"role": user.role, "uid": user.user_id})
    payload = {"user": user.to_client()}
    if extra:
        payload.update(extra)
    response = jsonify(payload)
    set_access_cookies(response, token)
    return response, status


def _find_by_identifier(identifier):
    clean = (identifier or "").strip().lower()
    if not clean:
        return None
    return db.session.execute(
        select(User).where(or_(func.lower(User.email) == clean, func.lower(User.user_id) == clean))
    ).scalar_one_or_none()


def _exchange_google_code(code, redirect_uri):
    """Exchange Google authorization code for verified user profile."""
    hook = current_app.extensions.get("google_oauth_exchange")
    if callable(hook):
        return hook(code=code, redirect_uri=redirect_uri)

    token_body = urllib.parse.urlencode(
        {
            "code": code,
            "client_id": current_app.config["GOOGLE_CLIENT_ID"],
            "client_secret": current_app.config["GOOGLE_CLIENT_SECRET"],
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
    ).encode("utf-8")
    token_req = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=token_body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urllib.request.urlopen(token_req, timeout=12) as resp:
        tokens = json.loads(resp.read().decode("utf-8"))

    access_token = tokens.get("access_token")
    if not access_token:
        raise ValueError("Google did not return an access token.")

    info_req = urllib.request.Request(
        "https://openidconnect.googleapis.com/v1/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
        method="GET",
    )
    with urllib.request.urlopen(info_req, timeout=12) as resp:
        return json.loads(resp.read().decode("utf-8"))


@auth_bp.post("/register")
@limiter.limit(_auth_limit)
def register():
    payload, error = validate_registration(request.get_json(silent=True) or {})
    if error:
        return jsonify({"error": error}), 400

    if db.session.execute(select(User.id).where(User.email == payload["email"])).scalar_one_or_none():
        return jsonify({"error": "An account with this email already exists."}), 409

    def human_id_exists(candidate):
        return db.session.execute(select(User.id).where(User.user_id == candidate)).scalar_one_or_none() is not None

    user = User(
        id=new_id("u"),
        user_id=make_human_user_id(ACCOUNT_PREFIX[payload["userType"]], payload["city"], human_id_exists),
        full_name=payload["name"],
        email=payload["email"],
        password_hash=hash_password(payload["password"]),
        auth_provider="LOCAL",
        email_verified=False,
        phone=payload["mobile"],
        account_type=payload["userType"],
        role="USER",
        organisation_name=payload["organisationName"],
        address=payload["address"],
        city=payload["city"],
        state=payload["state"],
        pincode=payload["pincode"],
    )
    db.session.add(user)
    notify(
        user.id,
        "WELCOME",
        "Welcome to ArogyaX",
        f"Your account ID is {user.user_id}. You can now request or donate durable medical equipment.",
        "browse",
    )
    db.session.commit()
    return _issue_response(user, 201)


@auth_bp.post("/login")
@limiter.limit(_auth_limit)
def login():
    data = request.get_json(silent=True) or {}
    identifier = (data.get("identifier") or "").strip()
    password = data.get("password") or ""
    mode = data.get("mode") or "people"

    if not identifier or not password:
        return jsonify({"error": "Please enter your email (or userId) and password."}), 400

    user = _find_by_identifier(identifier)
    if user is None or not verify_password(user.password_hash, password):
        return jsonify({"error": "Invalid email/userId or password."}), 401
    if user.is_suspended:
        return jsonify({"error": "This account has been suspended by an Administrator."}), 403
    if mode == "admin" and user.role != "ADMIN":
        return jsonify({"error": "Access denied: this account does not have Administrator privileges."}), 403
    if mode == "people" and user.role == "ADMIN":
        return jsonify({"error": "Please use the Administrator Login tab for admin accounts."}), 400

    return _issue_response(user)


@auth_bp.get("/google/status")
def google_status():
    oauth_ok = _google_configured()
    smtp_ok = _smtp_ready()
    return jsonify(
        {
            "oauthConfigured": oauth_ok,
            "smtpConfigured": smtp_ok,
            "ready": oauth_ok and smtp_ok,
            "redirectUri": _google_redirect_uri(),
        }
    )


@auth_bp.get("/google/start")
@limiter.limit(_auth_limit)
def google_start():
    portal = (request.args.get("portal") or "recipient").strip().lower()
    if portal not in ("recipient", "seller"):
        portal = "recipient"

    missing = []
    if not _google_configured():
        missing.append("GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET")
    if not _smtp_ready():
        missing.append("SMTP_USER / SMTP_PASSWORD (Gmail App Password)")
    if missing:
        msg = "Google + Gmail OTP login is not configured yet. Set " + " and ".join(missing) + " in backend/.env."
        if request.args.get("format") == "json":
            return jsonify({"error": msg}), 503
        return _login_redirect(portal=portal, google_error=msg)

    state_token = secrets.token_urlsafe(24)
    redirect_uri = _google_redirect_uri()
    params = urllib.parse.urlencode(
        {
            "client_id": current_app.config["GOOGLE_CLIENT_ID"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state_token,
            "prompt": "select_account",
        }
    )
    response = redirect(f"https://accounts.google.com/o/oauth2/v2/auth?{params}")
    _set_signed_cookie(
        response,
        OAUTH_STATE_COOKIE,
        {"state": state_token, "portal": portal, "redirect_uri": redirect_uri},
        max_age=600,
    )
    return response


@auth_bp.get("/google/callback")
@limiter.limit(_auth_limit)
def google_callback():
    state_data = _read_signed_cookie(OAUTH_STATE_COOKIE, max_age=600) or {}
    portal = state_data.get("portal") if state_data.get("portal") in ("recipient", "seller") else "recipient"

    if request.args.get("error"):
        err_desc = request.args.get("error_description") or request.args.get("error")
        resp = _login_redirect(portal=portal, google_error=f"Google sign-in was cancelled or denied ({err_desc}).")
        resp.delete_cookie(OAUTH_STATE_COOKIE, path="/")
        return resp

    code = (request.args.get("code") or "").strip()
    state = (request.args.get("state") or "").strip()
    if not code or not state or state != state_data.get("state"):
        resp = _login_redirect(portal=portal, google_error="Invalid or expired Google OAuth state. Please try again.")
        resp.delete_cookie(OAUTH_STATE_COOKIE, path="/")
        return resp

    try:
        profile = _exchange_google_code(code, state_data.get("redirect_uri") or _google_redirect_uri())
    except Exception as exc:  # noqa: BLE001
        current_app.logger.warning("Google OAuth exchange failed: %s", exc)
        resp = _login_redirect(portal=portal, google_error="Could not verify your Google account. Please try again.")
        resp.delete_cookie(OAUTH_STATE_COOKIE, path="/")
        return resp

    email = (profile.get("email") or "").strip().lower()
    google_sub = (profile.get("sub") or "").strip()
    full_name = (profile.get("name") or email.split("@")[0] or "ArogyaX User").strip()[:120]
    email_verified = bool(profile.get("email_verified"))

    if not email or not google_sub or not email_verified:
        resp = _login_redirect(portal=portal, google_error="Google account must have a verified email address.")
        resp.delete_cookie(OAUTH_STATE_COOKIE, path="/")
        return resp

    existing = db.session.execute(
        select(User).where(or_(User.google_sub == google_sub, func.lower(User.email) == email))
    ).scalar_one_or_none()
    if existing:
        if existing.is_suspended:
            resp = _login_redirect(portal=portal, google_error="This account has been suspended by an Administrator.")
            resp.delete_cookie(OAUTH_STATE_COOKIE, path="/")
            return resp
        if existing.role == "ADMIN":
            resp = _login_redirect(
                portal="admin",
                google_error="Administrator accounts must sign in via the Administrator Login tab.",
            )
            resp.delete_cookie(OAUTH_STATE_COOKIE, path="/")
            return resp

    expiry_mins = max(3, int(current_app.config.get("OTP_EXPIRY_MINUTES") or 10))
    challenge_id = new_id("otp")
    otp_code = generate_otp_code()
    now = utcnow()
    challenge = EmailOtpChallenge(
        id=challenge_id,
        email=email,
        google_sub=google_sub,
        full_name=full_name,
        portal=portal,
        otp_hash=hash_otp(challenge_id, otp_code),
        attempts=0,
        max_attempts=5,
        expires_at=now + timedelta(minutes=expiry_mins),
        last_sent_at=now,
    )
    db.session.add(challenge)

    sent, send_err = send_otp_email(email, full_name, otp_code, expires_minutes=expiry_mins)
    if not sent:
        db.session.rollback()
        resp = _login_redirect(portal=portal, google_error=send_err)
        resp.delete_cookie(OAUTH_STATE_COOKIE, path="/")
        return resp

    db.session.commit()
    resp = _login_redirect(
        portal=portal,
        google_otp=challenge_id,
        email=mask_email(email),
    )
    resp.delete_cookie(OAUTH_STATE_COOKIE, path="/")
    _set_signed_cookie(resp, OTP_CHALLENGE_COOKIE, {"challenge_id": challenge_id}, max_age=expiry_mins * 60 + 60)
    return resp


@auth_bp.post("/google/verify-otp")
@limiter.limit(_auth_limit)
def google_verify_otp():
    data = request.get_json(silent=True) or {}
    challenge_id = (data.get("challengeId") or "").strip()
    otp = (data.get("otp") or "").strip()

    cookie_data = _read_signed_cookie(OTP_CHALLENGE_COOKIE, max_age=900)
    if not challenge_id or not otp or not cookie_data or cookie_data.get("challenge_id") != challenge_id:
        return jsonify({"error": "OTP session is missing or expired. Please sign in with Google again."}), 400

    challenge = db.session.get(EmailOtpChallenge, challenge_id)
    now = utcnow()
    if not challenge or challenge.consumed_at is not None:
        return jsonify({"error": "This OTP challenge is no longer valid. Please restart Google sign-in."}), 400
    if now > challenge.expires_at:
        return jsonify({"error": "The OTP code has expired. Click Resend OTP or sign in with Google again."}), 400
    if challenge.attempts >= challenge.max_attempts:
        return jsonify({"error": "Too many incorrect OTP attempts. Please sign in with Google again."}), 429

    challenge.attempts += 1
    if not verify_otp_hash(challenge.id, otp, challenge.otp_hash):
        remaining = max(0, challenge.max_attempts - challenge.attempts)
        db.session.commit()
        return jsonify(
            {
                "error": (
                    f"Incorrect verification code. {remaining} attempt(s) remaining."
                    if remaining
                    else "Too many incorrect OTP attempts. Please sign in with Google again."
                )
            }
        ), (401 if remaining else 429)

    challenge.consumed_at = now
    user = db.session.execute(
        select(User).where(or_(User.google_sub == challenge.google_sub, func.lower(User.email) == challenge.email))
    ).scalar_one_or_none()

    status_code = 200
    if user:
        if user.is_suspended:
            db.session.commit()
            return jsonify({"error": "This account has been suspended by an Administrator."}), 403
        if user.role == "ADMIN":
            db.session.commit()
            return jsonify({"error": "Administrator accounts must sign in via the Administrator Login tab."}), 400
        if not user.google_sub:
            user.google_sub = challenge.google_sub
        user.email_verified = True
        if not user.is_verified:
            user.is_verified = True
    else:
        def human_id_exists(candidate):
            return db.session.execute(select(User.id).where(User.user_id == candidate)).scalar_one_or_none() is not None

        user = User(
            id=new_id("u"),
            user_id=make_human_user_id("USR", "IND", human_id_exists),
            full_name=challenge.full_name or challenge.email.split("@")[0],
            email=challenge.email,
            password_hash=hash_password(secrets.token_urlsafe(32)),
            google_sub=challenge.google_sub,
            auth_provider="GOOGLE",
            email_verified=True,
            phone="",
            account_type="INDIVIDUAL",
            role="USER",
            city="Bhopal",
            state="Madhya Pradesh",
            is_verified=True,
        )
        db.session.add(user)
        db.session.flush()
        notify(
            user.id,
            "WELCOME",
            "Welcome to ArogyaX",
            f"Your Google-verified account ID is {user.user_id}. You can now request or donate durable medical equipment.",
            "browse",
        )
        status_code = 201

    db.session.commit()
    extra = {"newAccount": True} if status_code == 201 else None
    response, code = _issue_response(user, status_code, extra=extra)
    response.delete_cookie(OTP_CHALLENGE_COOKIE, path="/")
    return response, code


@auth_bp.post("/complete-signup")
@limiter.limit(_auth_limit)
@jwt_required()
def complete_signup():
    """After Google sign-up the user picks a username and password for later sign-in."""
    from ..utils.validation import clean_str

    user = db.session.get(User, get_jwt_identity())
    if not user:
        return jsonify({"error": "Session user no longer exists."}), 401
    if user.is_suspended:
        return jsonify({"error": "This account has been suspended by an Administrator."}), 403

    data = request.get_json(silent=True) or {}
    username = clean_str(data.get("username"), 32)
    password = data.get("password") or ""
    if not username:
        return jsonify({"error": "Please choose a username."}), 400
    if len(username) < 3 or len(username) > 24 or not all(c.isalnum() or c in "._-" for c in username):
        return jsonify(
            {"error": "Username must be 3 to 24 characters and use only letters, numbers, dot, dash or underscore."}
        ), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400

    clash = db.session.execute(
        select(User.id).where(func.lower(User.user_id) == username.lower(), User.id != user.id)
    ).scalar_one_or_none()
    if clash:
        return jsonify({"error": "That username is already taken. Please choose another one."}), 409

    user.user_id = username
    user.password_hash = hash_password(password)
    db.session.commit()
    response, code = _issue_response(user)
    return response, code


@auth_bp.post("/google/resend-otp")
@limiter.limit(_auth_limit)
def google_resend_otp():
    data = request.get_json(silent=True) or {}
    challenge_id = (data.get("challengeId") or "").strip()
    cookie_data = _read_signed_cookie(OTP_CHALLENGE_COOKIE, max_age=900)
    if not challenge_id or not cookie_data or cookie_data.get("challenge_id") != challenge_id:
        return jsonify({"error": "OTP session is missing or expired. Please sign in with Google again."}), 400

    challenge = db.session.get(EmailOtpChallenge, challenge_id)
    now = utcnow()
    if not challenge or challenge.consumed_at is not None:
        return jsonify({"error": "This OTP challenge is no longer valid."}), 400

    elapsed = (now - challenge.last_sent_at).total_seconds()
    if elapsed < RESEND_COOLDOWN_SECONDS:
        wait = int(RESEND_COOLDOWN_SECONDS - elapsed) + 1
        return jsonify({"error": f"Please wait {wait}s before requesting another OTP."}), 429

    expiry_mins = max(3, int(current_app.config.get("OTP_EXPIRY_MINUTES") or 10))
    otp_code = generate_otp_code()
    challenge.otp_hash = hash_otp(challenge.id, otp_code)
    challenge.attempts = 0
    challenge.expires_at = now + timedelta(minutes=expiry_mins)
    challenge.last_sent_at = now

    sent, send_err = send_otp_email(challenge.email, challenge.full_name, otp_code, expires_minutes=expiry_mins)
    if not sent:
        db.session.rollback()
        return jsonify({"error": send_err}), 503

    db.session.commit()
    return jsonify({"ok": True, "maskedEmail": mask_email(challenge.email)})


@auth_bp.post("/google/cancel-otp")
def google_cancel_otp():
    response = jsonify({"ok": True})
    response.delete_cookie(OTP_CHALLENGE_COOKIE, path="/")
    return response


@auth_bp.post("/logout")
def logout():
    response = jsonify({"ok": True})
    unset_access_cookies(response)
    response.delete_cookie(OTP_CHALLENGE_COOKIE, path="/")
    response.delete_cookie(OAUTH_STATE_COOKIE, path="/")
    return response


@auth_bp.get("/me")
@jwt_required()
def me():
    user = db.session.get(User, get_jwt_identity())
    if not user:
        return jsonify({"error": "Session user no longer exists."}), 401
    return jsonify({"user": user.to_client()})


@auth_bp.route("/profile", methods=["GET", "PUT"])
@jwt_required()
def profile():
    from ..utils.security import require_active_user
    from ..utils.validation import clean_str

    user, err = require_active_user()
    if err:
        return err
    if request.method == "GET":
        return jsonify({"user": user.to_client()})

    data = request.get_json(silent=True) or {}
    if "name" in data:
        name = clean_str(data.get("name"), 120)
        if not name:
            return jsonify({"error": "Name cannot be empty."}), 400
        user.full_name = name
    if "mobile" in data:
        user.phone = clean_str(data.get("mobile"), 24)
    if "city" in data:
        user.city = clean_str(data.get("city"), 80)
    if "state" in data:
        user.state = clean_str(data.get("state"), 80)
    if "pincode" in data:
        user.pincode = clean_str(data.get("pincode"), 10)
    if "address" in data:
        user.address = clean_str(data.get("address"), 255)
    if "organisationName" in data:
        user.organisation_name = clean_str(data.get("organisationName"), 160)
    db.session.commit()
    return jsonify({"user": user.to_client()})


@auth_bp.post("/profile/avatar")
@jwt_required()
def upload_avatar():
    """Upload or replace the signed-in user's profile photo."""
    from pathlib import Path

    from ..utils.security import require_active_user
    from .listings import validate_image_file

    user, err = require_active_user()
    if err:
        return err
    file_storage = request.files.get("avatar")
    if not file_storage or not file_storage.filename:
        return jsonify({"error": "Attach an image file named 'avatar'."}), 400
    mime, error = validate_image_file(file_storage)
    if error:
        return jsonify({"error": error}), 400
    ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[mime]
    safe_id = "".join(ch for ch in str(user.id) if ch.isalnum() or ch in "-_")[:64]
    target_dir = Path(current_app.config["UPLOAD_FOLDER"]) / "avatars"
    target_dir.mkdir(parents=True, exist_ok=True)
    for old in target_dir.glob(f"{safe_id}.*"):
        try:
            old.unlink()
        except OSError:
            pass
    file_storage.save(target_dir / f"{safe_id}{ext}")
    client = user.to_client()
    return jsonify({"ok": True, "avatarUrl": client.get("avatarUrl", ""), "user": client})


@auth_bp.put("/profile/password")
@jwt_required()
def change_password():
    """Change the password for the signed-in user after checking the current password."""
    from ..utils.security import require_active_user

    user, err = require_active_user()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    current = data.get("currentPassword") or ""
    new = data.get("newPassword") or ""
    if not current or not new:
        return jsonify({"error": "Current and new password are required."}), 400
    if not verify_password(user.password_hash, current):
        return jsonify({"error": "Current password is incorrect."}), 400
    if len(new) < 6:
        return jsonify({"error": "New password must be at least 6 characters."}), 400
    if new == current:
        return jsonify({"error": "New password must be different from the current password."}), 400
    user.password_hash = hash_password(new)
    db.session.commit()
    return jsonify({"ok": True})


@auth_bp.post("/forgot-password")
@limiter.limit(_auth_limit)
def forgot_password():
    # Development-only reset workflow. Production must replace this with an
    # emailed single-use token flow (SMTP configured via environment).
    if os.environ.get("AROGYAX_DEV_RESET", "true").lower() != "true":
        return jsonify(
            {"error": "Password reset email delivery is not configured. Contact an administrator."}
        ), 501

    data = request.get_json(silent=True) or {}
    user = _find_by_identifier(data.get("identifier"))
    new_password = data.get("newPassword") or ""
    if user is None:
        return jsonify({"error": "No account found matching that email or userId."}), 404
    if len(new_password) < 6:
        return jsonify({"error": "New password must be at least 6 characters."}), 400

    user.password_hash = hash_password(new_password)
    db.session.commit()
    return jsonify({"ok": True, "user": user.to_client()})
