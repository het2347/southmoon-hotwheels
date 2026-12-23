import hashlib
import hmac
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Config
from utils.validation import is_valid_email, validate_password, slugify
from utils.security import hash_password, verify_password, create_access_token, decode_access_token
from services.otp_service import generate_otp, _hash_otp
from services.razorpay_service import verify_payment_signature, verify_webhook_signature


def test_email_validation():
    assert is_valid_email("collector@southmoon.store")
    assert not is_valid_email("invalid-email")
    assert not is_valid_email("")


def test_password_policy_and_hashing():
    assert validate_password("short") is not None
    assert validate_password("allletters") is not None
    assert validate_password("12345678") is not None
    assert validate_password("HotWheels2025") is None

    hashed = hash_password("HotWheels2025")
    assert hashed != "HotWheels2025"
    assert verify_password("HotWheels2025", hashed)
    assert not verify_password("WrongPass123", hashed)


def test_jwt_roundtrip():
    token = create_access_token("507f1f77bcf86cd799439011", "customer", "user@example.com")
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == "507f1f77bcf86cd799439011"
    assert payload["role"] == "customer"


def test_otp_format_and_hashing():
    otp = generate_otp()
    assert len(otp) == 6 and otp.isdigit()
    h1 = _hash_otp(otp, "a@b.com", "signup")
    h2 = _hash_otp(otp, "a@b.com", "reset_password")
    assert h1 != h2
    assert otp not in h1


def test_slugify():
    assert slugify("Collector Editions!") == "collector-editions"
    assert slugify("  Nissan Skyline GT-R  ") == "nissan-skyline-gt-r"


def test_razorpay_signature_verification():
    orig_id = Config.RAZORPAY_KEY_ID
    orig_secret = Config.RAZORPAY_KEY_SECRET
    orig_wh = Config.RAZORPAY_WEBHOOK_SECRET
    try:
        Config.RAZORPAY_KEY_ID = "rzp_test_123"
        Config.RAZORPAY_KEY_SECRET = "test_secret_abc"
        Config.RAZORPAY_WEBHOOK_SECRET = "wh_secret_xyz"

        sig = hmac.new(b"test_secret_abc", b"order_123|pay_456", hashlib.sha256).hexdigest()
        assert verify_payment_signature("order_123", "pay_456", sig)
        assert not verify_payment_signature("order_123", "pay_456", "bad_signature")

        raw = b'{"event":"payment.captured"}'
        wh_sig = hmac.new(b"wh_secret_xyz", raw, hashlib.sha256).hexdigest()
        assert verify_webhook_signature(raw, wh_sig)
        assert not verify_webhook_signature(raw, "tampered")
    finally:
        Config.RAZORPAY_KEY_ID = orig_id
        Config.RAZORPAY_KEY_SECRET = orig_secret
        Config.RAZORPAY_WEBHOOK_SECRET = orig_wh
