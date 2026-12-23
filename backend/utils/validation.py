import re
from bson import ObjectId

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^[0-9+\-\s()]{7,20}$")
SLUG_RE = re.compile(r"[^a-z0-9]+")


def normalize_email(email: str | None) -> str:
    return (email or "").strip().lower()


def is_valid_email(email: str) -> bool:
    return bool(EMAIL_RE.match(email)) and len(email) <= 254


def validate_password(password: str | None) -> str | None:
    if not password:
        return "Password is required."
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if len(password) > 128:
        return "Password must be at most 128 characters long."
    if not re.search(r"[A-Za-z]", password):
        return "Password must contain at least one letter."
    if not re.search(r"[0-9]", password):
        return "Password must contain at least one number."
    return None


def is_valid_phone(phone: str | None) -> bool:
    return bool(phone and PHONE_RE.match(phone.strip()))


def parse_object_id(value: str | None) -> ObjectId | None:
    if not value or not isinstance(value, str):
        return None
    if not ObjectId.is_valid(value):
        return None
    return ObjectId(value)


def slugify(text: str) -> str:
    slug = SLUG_RE.sub("-", (text or "").strip().lower()).strip("-")
    return slug or "item"


def sanitize_text(value: str | None, max_length: int = 500) -> str:
    if value is None:
        return ""
    cleaned = str(value).strip()
    return cleaned[:max_length]


def safe_float(value, default: float | None = None) -> float | None:
    try:
        num = float(value)
        if num != num:  # NaN check
            return default
        return num
    except (TypeError, ValueError):
        return default


def safe_int(value, default: int | None = None) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default
