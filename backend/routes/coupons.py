from flask import Blueprint, request, g
from database import get_db
from routes.cart import build_cart_summary
from utils.responses import ok, fail
from utils.security import auth_required
from utils.validation import sanitize_text

coupons_bp = Blueprint("coupons", __name__, url_prefix="/api/coupons")


@coupons_bp.post("/validate")
@auth_required
def validate_coupon():
    body = request.get_json(silent=True) or {}
    code = sanitize_text(body.get("code"), 40).upper()
    if not code:
        return fail("Please enter a coupon code.", 400)

    db = get_db()
    summary, error = build_cart_summary(db, g.current_user["_id"], code)
    if error:
        return fail(error, 400)
    return ok(summary, message=f"Coupon {code} applied! You saved ₹{summary['discount']:,.2f}.")
