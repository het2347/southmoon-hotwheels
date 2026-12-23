import os
from dotenv import load_dotenv

load_dotenv()


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    FLASK_ENV = os.getenv("FLASK_ENV", "development").lower()
    IS_PRODUCTION = FLASK_ENV == "production"
    PORT = int(os.getenv("PORT", "5000"))

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret-change-in-production")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", SECRET_KEY)
    JWT_EXPIRES_HOURS = int(os.getenv("JWT_EXPIRES_HOURS", "24"))
    COOKIE_NAME = os.getenv("AUTH_COOKIE_NAME", "southmoon_token")
    COOKIE_SECURE = _as_bool(os.getenv("COOKIE_SECURE"), default=IS_PRODUCTION)
    COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "Lax" if not IS_PRODUCTION else "None")

    MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
    DATABASE_NAME = os.getenv("DATABASE_NAME", "southmoon_hotwheels")
    USE_MONGOMOCK = (
        False if IS_PRODUCTION else _as_bool(os.getenv("USE_MONGOMOCK"), default=False)
    )

    FRONTEND_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "FRONTEND_ORIGIN",
            "http://127.0.0.1:5500,http://localhost:5500,http://localhost:3000",
        ).split(",")
        if origin.strip()
    ]

    MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USE_TLS = _as_bool(os.getenv("MAIL_USE_TLS"), default=True)
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_FROM = os.getenv("MAIL_FROM", "SouthMoon Store <no-reply@southmoon.store>")
    BREVO_API_KEY = os.getenv("BREVO_API_KEY", "")
    BREVO_SENDER_EMAIL = os.getenv("BREVO_SENDER_EMAIL", "")
    BREVO_SENDER_NAME = os.getenv("BREVO_SENDER_NAME", "SouthMoon Store")
    RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
    RESEND_FROM = os.getenv("RESEND_FROM", "SouthMoon Store <onboarding@resend.dev>")
    DEV_EMAIL_TO_CONSOLE = (
        False if IS_PRODUCTION else _as_bool(os.getenv("DEV_EMAIL_TO_CONSOLE"), default=True)
    )

    RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "")
    RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "")
    RAZORPAY_WEBHOOK_SECRET = os.getenv("RAZORPAY_WEBHOOK_SECRET", "")

    CLOUDINARY_CLOUD_NAME = os.getenv("CLOUDINARY_CLOUD_NAME", "")
    CLOUDINARY_API_KEY = os.getenv("CLOUDINARY_API_KEY", "")
    CLOUDINARY_API_SECRET = os.getenv("CLOUDINARY_API_SECRET", "")

    CURRENCY = os.getenv("CURRENCY", "INR")
    TAX_RATE = float(os.getenv("TAX_RATE", "0.18"))
    FREE_SHIPPING_THRESHOLD = float(os.getenv("FREE_SHIPPING_THRESHOLD", "1499"))
    FLAT_SHIPPING_FEE = float(os.getenv("FLAT_SHIPPING_FEE", "99"))

    OTP_EXPIRY_MINUTES = int(os.getenv("OTP_EXPIRY_MINUTES", "5"))
    OTP_MAX_ATTEMPTS = int(os.getenv("OTP_MAX_ATTEMPTS", "5"))
    OTP_RESEND_COOLDOWN_SECONDS = int(os.getenv("OTP_RESEND_COOLDOWN_SECONDS", "60"))
    REQUIRE_EMAIL_OTP = (
        True if IS_PRODUCTION else _as_bool(os.getenv("REQUIRE_EMAIL_OTP"), default=True)
    )
