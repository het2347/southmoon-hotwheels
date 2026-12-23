import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from config import Config
from database import get_db


def _hash_otp(otp: str, email: str, purpose: str) -> str:
    payload = f"{email}:{purpose}:{otp}".encode("utf-8")
    return hmac.new(Config.SECRET_KEY.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def generate_otp() -> str:
    return f"{secrets.randbelow(900000) + 100000}"


def check_resend_cooldown(email: str, purpose: str) -> int:
    """Returns remaining cooldown seconds (0 if allowed to send)."""
    db = get_db()
    latest = db.otp_verifications.find_one(
        {"email": email, "purpose": purpose},
        sort=[("created_at", -1)],
    )
    if not latest or not latest.get("created_at"):
        return 0
    created_at = latest["created_at"]
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    elapsed = (datetime.now(timezone.utc) - created_at).total_seconds()
    remaining = int(Config.OTP_RESEND_COOLDOWN_SECONDS - elapsed)
    return max(0, remaining)


def create_otp_record(email: str, purpose: str) -> str:
    """Invalidates previous unverified OTPs for email+purpose and stores a hashed new OTP."""
    db = get_db()
    now = datetime.now(timezone.utc)
    otp_code = generate_otp()
    otp_hash = _hash_otp(otp_code, email, purpose)

    # Mark previous active OTPs as superseded/used
    db.otp_verifications.update_many(
        {"email": email, "purpose": purpose, "verified_at": None, "invalidated": {"$ne": True}},
        {"$set": {"invalidated": True}},
    )

    db.otp_verifications.insert_one(
        {
            "email": email,
            "purpose": purpose,
            "otp_hash": otp_hash,
            "attempts": 0,
            "max_attempts": Config.OTP_MAX_ATTEMPTS,
            "expires_at": now + timedelta(minutes=Config.OTP_EXPIRY_MINUTES),
            "verified_at": None,
            "invalidated": False,
            "created_at": now,
        }
    )
    return otp_code


def verify_otp_record(email: str, purpose: str, otp_code: str) -> tuple[bool, str]:
    db = get_db()
    now = datetime.now(timezone.utc)

    record = db.otp_verifications.find_one(
        {"email": email, "purpose": purpose, "invalidated": {"$ne": True}},
        sort=[("created_at", -1)],
    )
    if not record:
        return False, "No active verification code found. Please request a new one."

    if record.get("verified_at") is not None:
        return False, "This verification code has already been used."

    expires_at = record["expires_at"]
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if now > expires_at:
        db.otp_verifications.update_one({"_id": record["_id"]}, {"$set": {"invalidated": True}})
        return False, "Verification code has expired. Please request a new one."

    attempts = int(record.get("attempts", 0))
    max_attempts = int(record.get("max_attempts", Config.OTP_MAX_ATTEMPTS))
    if attempts >= max_attempts:
        db.otp_verifications.update_one({"_id": record["_id"]}, {"$set": {"invalidated": True}})
        return False, "Too many failed attempts. Please request a new verification code."

    expected_hash = _hash_otp((otp_code or "").strip(), email, purpose)
    if not hmac.compare_digest(expected_hash, record.get("otp_hash", "")):
        new_attempts = attempts + 1
        update = {"$set": {"attempts": new_attempts}}
        if new_attempts >= max_attempts:
            update["$set"]["invalidated"] = True
        db.otp_verifications.update_one({"_id": record["_id"]}, update)
        remaining = max(0, max_attempts - new_attempts)
        if remaining == 0:
            return False, "Incorrect code. Attempt limit reached; please request a new code."
        return False, f"Incorrect verification code. {remaining} attempt(s) remaining."

    db.otp_verifications.update_one(
        {"_id": record["_id"]},
        {"$set": {"verified_at": now, "invalidated": True}},
    )
    return True, "Verified."
