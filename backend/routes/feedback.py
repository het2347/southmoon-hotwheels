from datetime import datetime, timezone
from flask import Blueprint, request, g

from database import get_db
from utils.responses import ok, fail
from utils.security import optional_auth
from utils.validation import safe_int, sanitize_text

feedback_bp = Blueprint("feedback", __name__, url_prefix="/api/feedback")

VALID_CATEGORIES = {
    "Product Quality",
    "Packaging & Condition",
    "Website Experience",
    "Delivery Speed",
    "Customer Support",
    "General",
}


@feedback_bp.get("")
def list_feedback():
    db = get_db()
    docs = list(db.feedback.find({}).sort("created_at", -1).limit(50))

    total = db.feedback.count_documents({})
    breakdown = {str(star): 0 for star in range(1, 6)}
    rating_sum = 0
    for d in db.feedback.find({}, {"rating": 1}):
        r = int(d.get("rating", 0))
        if 1 <= r <= 5:
            breakdown[str(r)] += 1
            rating_sum += r

    avg_rating = round(rating_sum / total, 1) if total > 0 else 0.0
    return ok(
        {
            "items": docs,
            "summary": {
                "total": total,
                "average": avg_rating,
                "breakdown": breakdown,
            },
        }
    )


@feedback_bp.post("")
@optional_auth
def create_feedback():
    body = request.get_json(silent=True) or {}
    rating = safe_int(body.get("rating"))
    category = sanitize_text(body.get("category") or "General", 60)
    comment = sanitize_text(body.get("comment"), 1000)

    if rating is None or rating < 1 or rating > 5:
        return fail("Please select a star rating between 1 and 5.", 400)
    if len(comment) < 3:
        return fail("Please write a short feedback comment (at least 3 characters).", 400)
    if category not in VALID_CATEGORIES:
        category = "General"

    user = getattr(g, "current_user", None)
    if user:
        author_name = user.get("name", "Collector")
        user_id = user["_id"]
        is_verified = bool(user.get("is_email_verified", False))
    else:
        author_name = sanitize_text(body.get("name"), 80) or "Guest Collector"
        user_id = None
        is_verified = False

    now = datetime.now(timezone.utc)
    doc = {
        "user_id": user_id,
        "author_name": author_name,
        "is_verified": is_verified,
        "rating": int(rating),
        "category": category,
        "comment": comment,
        "created_at": now,
    }
    res = get_db().feedback.insert_one(doc)
    created = get_db().feedback.find_one({"_id": res.inserted_id})
    return ok(created, message="Thank you for your feedback & rating!", status=201)
