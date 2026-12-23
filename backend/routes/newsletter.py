from datetime import datetime, timezone
from flask import Blueprint, request
from database import get_db
from utils.responses import ok, fail
from utils.validation import normalize_email, is_valid_email

newsletter_bp = Blueprint("newsletter", __name__, url_prefix="/api/newsletter")


@newsletter_bp.post("")
def subscribe():
    body = request.get_json(silent=True) or {}
    email = normalize_email(body.get("email"))
    if not is_valid_email(email):
        return fail("Please enter a valid email address.", 400)
    db = get_db()
    db.newsletter_subscribers.update_one(
        {"email": email},
        {"$set": {"is_active": True}, "$setOnInsert": {"subscribed_at": datetime.now(timezone.utc)}},
        upsert=True,
    )
    return ok(message="Subscribed to SouthMoon Hot Wheels drops and restock alerts!")
