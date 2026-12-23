from datetime import datetime, timezone
from flask import Blueprint, request, g

from database import get_db
from utils.responses import ok, fail
from utils.security import auth_required
from utils.validation import parse_object_id

wishlist_bp = Blueprint("wishlist", __name__, url_prefix="/api/wishlist")


@wishlist_bp.get("")
@auth_required
def get_wishlist():
    db = get_db()
    doc = db.wishlists.find_one({"user_id": g.current_user["_id"]}) or {"product_ids": []}
    pids = doc.get("product_ids", [])
    products = list(db.products.find({"_id": {"$in": pids}, "is_active": True})) if pids else []
    return ok(products)


@wishlist_bp.post("")
@auth_required
def add_to_wishlist():
    body = request.get_json(silent=True) or {}
    pid = parse_object_id(body.get("product_id"))
    if not pid:
        return fail("Invalid product ID.", 400)

    db = get_db()
    product = db.products.find_one({"_id": pid, "is_active": True})
    if not product:
        return fail("Product not found.", 404)

    db.wishlists.update_one(
        {"user_id": g.current_user["_id"]},
        {
            "$addToSet": {"product_ids": pid},
            "$set": {"updated_at": datetime.now(timezone.utc)},
        },
        upsert=True,
    )
    return ok(message="Saved to your wishlist.")


@wishlist_bp.delete("/<product_id>")
@auth_required
def remove_from_wishlist(product_id: str):
    pid = parse_object_id(product_id)
    if not pid:
        return fail("Invalid product ID.", 400)

    db = get_db()
    db.wishlists.update_one(
        {"user_id": g.current_user["_id"]},
        {
            "$pull": {"product_ids": pid},
            "$set": {"updated_at": datetime.now(timezone.utc)},
        },
    )
    return ok(message="Removed from your wishlist.")
