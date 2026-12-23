from datetime import datetime, timezone
from flask import Blueprint, request, g, make_response

from config import Config
from database import get_db
from services.otp_service import create_otp_record, verify_otp_record, check_resend_cooldown
from services.email_service import send_otp_email
from utils.rate_limit import rate_limit
from utils.responses import ok, fail
from utils.security import (
    hash_password,
    verify_password,
    create_access_token,
    set_auth_cookie,
    clear_auth_cookie,
    sanitize_user,
    auth_required,
)
from utils.validation import normalize_email, is_valid_email, validate_password, sanitize_text, is_valid_phone

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
@rate_limit(max_requests=10, window_seconds=300, key_prefix="register")
def register():
    body = request.get_json(silent=True) or {}
    name = sanitize_text(body.get("name"), 100)
    email = normalize_email(body.get("email"))
    password = body.get("password") or ""
    confirm_password = body.get("confirm_password")

    errors = {}
    if len(name) < 2:
        errors["name"] = "Please enter your full name (at least 2 characters)."
    if not is_valid_email(email):
        errors["email"] = "Please enter a valid email address."
    pw_err = validate_password(password)
    if pw_err:
        errors["password"] = pw_err
    if confirm_password is not None and password != confirm_password:
        errors["confirm_password"] = "Passwords do not match."
    if errors:
        return fail("Please fix the highlighted errors.", 400, errors=errors)

    db = get_db()
    existing = db.users.find_one({"email": email})
    if existing and (existing.get("is_email_verified") or not Config.REQUIRE_EMAIL_OTP):
        return fail("An account with this email already exists. Please log in.", 409)

    now = datetime.now(timezone.utc)
    pw_hash = hash_password(password)

    # Direct signup mode (when REQUIRE_EMAIL_OTP=false in development)
    if not Config.REQUIRE_EMAIL_OTP:
        user_doc = {
            "name": name,
            "email": email,
            "phone": "",
            "password_hash": pw_hash,
            "role": "customer",
            "is_email_verified": True,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }
        res = db.users.insert_one(user_doc)
        user_doc["_id"] = res.inserted_id
        token = create_access_token(str(res.inserted_id), "customer", email)
        resp, status = ok(
            {
                "user": sanitize_user(user_doc),
                "token": token,
                "email_verification_required": False,
            },
            message="Account created and saved! Welcome to SouthMoon!",
            status=201,
        )
        response = make_response(resp, status)
        return set_auth_cookie(response, token)

    cooldown = check_resend_cooldown(email, "signup")
    if cooldown > 0:
        return fail(f"Please wait {cooldown} seconds before requesting another OTP.", 429)

    if existing and not existing.get("is_email_verified"):
        db.users.update_one(
            {"_id": existing["_id"]},
            {
                "$set": {
                    "name": name,
                    "password_hash": pw_hash,
                    "updated_at": now,
                }
            },
        )
    else:
        db.users.insert_one(
            {
                "name": name,
                "email": email,
                "phone": "",
                "password_hash": pw_hash,
                "role": "customer",
                "is_email_verified": False,
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            }
        )

    otp_code = create_otp_record(email, "signup")
    mail_result = send_otp_email(email, otp_code, "signup", recipient_name=name)
    if not mail_result.get("sent"):
        return fail(
            mail_result.get("error", "Failed to send verification email."),
            503,
            code="EMAIL_SEND_FAILED",
        )

    msg = "Verification OTP sent to your email address."
    if mail_result.get("mode") == "dev_console":
        msg = "Verification OTP generated (check backend console in dev mode)."
    return ok(
        {
            "email": email,
            "otp_expires_minutes": Config.OTP_EXPIRY_MINUTES,
            "resend_cooldown_seconds": Config.OTP_RESEND_COOLDOWN_SECONDS,
        },
        message=msg,
        status=201,
    )


@auth_bp.post("/resend-otp")
@rate_limit(max_requests=8, window_seconds=300, key_prefix="resend_otp")
def resend_otp():
    body = request.get_json(silent=True) or {}
    email = normalize_email(body.get("email"))
    purpose = body.get("purpose", "signup")
    if purpose not in {"signup", "reset_password"}:
        return fail("Invalid OTP purpose.", 400)
    if not is_valid_email(email):
        return fail("Please enter a valid email address.", 400)

    db = get_db()
    user = db.users.find_one({"email": email})
    if purpose == "signup":
        if not user:
            return fail("No pending registration found for this email.", 404)
        if user.get("is_email_verified"):
            return fail("This email is already verified. Please log in.", 409)
    else:
        if not user:
            return ok(
                {"email": email, "resend_cooldown_seconds": Config.OTP_RESEND_COOLDOWN_SECONDS},
                message="If that email exists, a reset code has been sent.",
            )

    cooldown = check_resend_cooldown(email, purpose)
    if cooldown > 0:
        return fail(f"Please wait {cooldown} seconds before requesting another OTP.", 429)

    otp_code = create_otp_record(email, purpose)
    mail_result = send_otp_email(email, otp_code, purpose, recipient_name=user.get("name", "Collector"))
    if not mail_result.get("sent"):
        return fail(mail_result.get("error", "Failed to send OTP email."), 503)

    return ok(
        {
            "email": email,
            "otp_expires_minutes": Config.OTP_EXPIRY_MINUTES,
            "resend_cooldown_seconds": Config.OTP_RESEND_COOLDOWN_SECONDS,
        },
        message="A new verification code has been sent.",
    )


@auth_bp.post("/verify-otp")
@rate_limit(max_requests=15, window_seconds=300, key_prefix="verify_otp")
def verify_otp():
    body = request.get_json(silent=True) or {}
    email = normalize_email(body.get("email"))
    otp = sanitize_text(body.get("otp"), 10)

    if not is_valid_email(email) or not otp.isdigit() or len(otp) != 6:
        return fail("Please provide a valid email and 6-digit OTP.", 400)

    db = get_db()
    user = db.users.find_one({"email": email})
    if not user:
        return fail("No account found for this email.", 404)
    if user.get("is_email_verified"):
        return fail("Email is already verified. Please log in.", 409)

    verified, reason = verify_otp_record(email, "signup", otp)
    if not verified:
        return fail(reason, 400, code="INVALID_OTP")

    now = datetime.now(timezone.utc)
    db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {"is_email_verified": True, "updated_at": now}},
    )
    user["is_email_verified"] = True

    token = create_access_token(str(user["_id"]), user.get("role", "customer"), user["email"])
    resp, status = ok(
        {"user": sanitize_user(user), "token": token},
        message="Email verified successfully. Welcome to SouthMoon!",
    )
    response = make_response(resp, status)
    return set_auth_cookie(response, token)


@auth_bp.post("/login")
@rate_limit(max_requests=15, window_seconds=300, key_prefix="login")
def login():
    body = request.get_json(silent=True) or {}
    email = normalize_email(body.get("email"))
    password = body.get("password") or ""

    if not is_valid_email(email) or not password:
        return fail("Please enter your email and password.", 400)

    db = get_db()
    user = db.users.find_one({"email": email})
    if not user or not verify_password(password, user.get("password_hash", "")):
        return fail("Invalid email or password.", 401, code="INVALID_CREDENTIALS")

    if user.get("is_active") is False:
        return fail("This account has been deactivated. Contact support.", 403)

    if not user.get("is_email_verified"):
        return fail(
            "Please verify your email address before logging in.",
            403,
            code="EMAIL_NOT_VERIFIED",
        )

    token = create_access_token(str(user["_id"]), user.get("role", "customer"), user["email"])
    resp, status = ok(
        {"user": sanitize_user(user), "token": token},
        message="Logged in successfully.",
    )
    response = make_response(resp, status)
    return set_auth_cookie(response, token)


@auth_bp.post("/logout")
def logout():
    resp, status = ok(message="Logged out successfully.")
    response = make_response(resp, status)
    return clear_auth_cookie(response)


@auth_bp.get("/me")
@auth_required
def me():
    return ok({"user": sanitize_user(g.current_user)})


@auth_bp.patch("/profile")
@auth_required
def update_profile():
    body = request.get_json(silent=True) or {}
    name = sanitize_text(body.get("name"), 100)
    phone = sanitize_text(body.get("phone"), 20)

    errors = {}
    if len(name) < 2:
        errors["name"] = "Name must be at least 2 characters."
    if phone and not is_valid_phone(phone):
        errors["phone"] = "Please enter a valid phone number."
    if errors:
        return fail("Please fix the highlighted errors.", 400, errors=errors)

    db = get_db()
    db.users.update_one(
        {"_id": g.current_user["_id"]},
        {"$set": {"name": name, "phone": phone, "updated_at": datetime.now(timezone.utc)}},
    )
    updated = db.users.find_one({"_id": g.current_user["_id"]})
    return ok({"user": sanitize_user(updated)}, message="Profile updated.")


@auth_bp.post("/change-password")
@auth_required
def change_password():
    body = request.get_json(silent=True) or {}
    current_password = body.get("current_password") or ""
    new_password = body.get("new_password") or ""

    if not verify_password(current_password, g.current_user.get("password_hash", "")):
        return fail("Current password is incorrect.", 400)
    pw_err = validate_password(new_password)
    if pw_err:
        return fail(pw_err, 400)

    db = get_db()
    db.users.update_one(
        {"_id": g.current_user["_id"]},
        {
            "$set": {
                "password_hash": hash_password(new_password),
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )
    return ok(message="Password updated successfully.")


@auth_bp.post("/forgot-password")
@rate_limit(max_requests=8, window_seconds=300, key_prefix="forgot_pw")
def forgot_password():
    body = request.get_json(silent=True) or {}
    email = normalize_email(body.get("email"))
    if not is_valid_email(email):
        return fail("Please enter a valid email address.", 400)

    db = get_db()
    user = db.users.find_one({"email": email})
    if user and user.get("is_active") is not False:
        cooldown = check_resend_cooldown(email, "reset_password")
        if cooldown > 0:
            return fail(f"Please wait {cooldown} seconds before requesting another reset code.", 429)
        otp_code = create_otp_record(email, "reset_password")
        send_otp_email(email, otp_code, "reset_password", recipient_name=user.get("name", "Collector"))

    return ok(
        {"email": email, "otp_expires_minutes": Config.OTP_EXPIRY_MINUTES},
        message="If an account with that email exists, a 6-digit password reset code has been sent.",
    )


@auth_bp.post("/reset-password")
@rate_limit(max_requests=10, window_seconds=300, key_prefix="reset_pw")
def reset_password():
    body = request.get_json(silent=True) or {}
    email = normalize_email(body.get("email"))
    otp = sanitize_text(body.get("otp"), 10)
    new_password = body.get("new_password") or ""

    if not is_valid_email(email) or not otp.isdigit() or len(otp) != 6:
        return fail("Please provide a valid email and 6-digit reset code.", 400)
    pw_err = validate_password(new_password)
    if pw_err:
        return fail(pw_err, 400)

    db = get_db()
    user = db.users.find_one({"email": email})
    if not user:
        return fail("Invalid email or reset code.", 400)

    verified, reason = verify_otp_record(email, "reset_password", otp)
    if not verified:
        return fail(reason, 400, code="INVALID_OTP")

    db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "password_hash": hash_password(new_password),
                "is_email_verified": True,
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )
    return ok(message="Password has been reset. You can now log in with your new password.")
