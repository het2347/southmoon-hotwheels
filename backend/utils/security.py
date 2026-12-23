import functools
from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from flask import request, g
from bson import ObjectId

from config import Config
from database import get_db
from utils.responses import fail


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: str, role: str, email: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "role": role,
        "email": email,
        "iat": now,
        "exp": now + timedelta(hours=Config.JWT_EXPIRES_HOURS),
    }
    return jwt.encode(payload, Config.JWT_SECRET_KEY, algorithm="HS256")


def decode_access_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, Config.JWT_SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def extract_token() -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        if token:
            return token
    cookie_token = request.cookies.get(Config.COOKIE_NAME)
    if cookie_token:
        return cookie_token
    return None


def set_auth_cookie(response, token: str):
    response.set_cookie(
        Config.COOKIE_NAME,
        token,
        max_age=Config.JWT_EXPIRES_HOURS * 3600,
        httponly=True,
        secure=Config.COOKIE_SECURE,
        samesite=Config.COOKIE_SAMESITE,
        path="/",
    )
    return response


def clear_auth_cookie(response):
    response.set_cookie(
        Config.COOKIE_NAME,
        "",
        max_age=0,
        httponly=True,
        secure=Config.COOKIE_SECURE,
        samesite=Config.COOKIE_SAMESITE,
        path="/",
    )
    return response


def sanitize_user(user_doc: dict) -> dict:
    return {
        "id": str(user_doc["_id"]),
        "name": user_doc.get("name", ""),
        "email": user_doc.get("email", ""),
        "phone": user_doc.get("phone", ""),
        "role": user_doc.get("role", "customer"),
        "is_email_verified": bool(user_doc.get("is_email_verified", False)),
        "created_at": user_doc.get("created_at"),
    }


def _load_current_user():
    token = extract_token()
    if not token:
        return None
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        return None
    if not ObjectId.is_valid(payload["sub"]):
        return None
    db = get_db()
    user = db.users.find_one({"_id": ObjectId(payload["sub"]), "is_active": {"$ne": False}})
    return user


def auth_required(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        user = _load_current_user()
        if not user:
            return fail("Authentication required. Please log in.", 401, code="AUTH_REQUIRED")
        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        user = _load_current_user()
        if not user:
            return fail("Authentication required. Please log in.", 401, code="AUTH_REQUIRED")
        if user.get("role") != "admin":
            return fail("Admin access required.", 403, code="FORBIDDEN")
        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper


def optional_auth(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        g.current_user = _load_current_user()
        return fn(*args, **kwargs)

    return wrapper
