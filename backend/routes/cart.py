from datetime import datetime, timezone
from bson import ObjectId
from flask import Blueprint, request, g

from config import Config
from database import get_db
from utils.responses import ok, fail
from utils.security import auth_required
from utils.validation import parse_object_id, safe_int, sanitize_text

cart_bp = Blueprint("cart", __name__, url_prefix="/api/cart")


def evaluate_coupon(db, code: str, subtotal: float) -> tuple[dict | None, float, str | None]:
    """Validate coupon code on server and return (coupon_doc, discount_amount, error_message)."""
    normalized = (code or "").strip().upper()
    if not normalized:
        return None, 0.0, None
    coupon = db.coupons.find_one({"code": normalized, "is_active": True})
    if not coupon:
        return None, 0.0, "Coupon code is invalid or inactive."

    expires_at = coupon.get("expires_at")
    if expires_at:
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > expires_at:
            return None, 0.0, "This coupon code has expired."

    usage_limit = coupon.get("usage_limit")
    used_count = int(coupon.get("used_count", 0))
    if usage_limit is not None and used_count >= int(usage_limit):
        return None, 0.0, "This coupon code has reached its usage limit."

    min_order = float(coupon.get("min_order", 0))
    if subtotal < min_order:
        return None, 0.0, f"Minimum order of ₹{min_order:,.0f} required for this coupon."

    discount_type = coupon.get("discount_type", "percent")
    discount_value = float(coupon.get("discount_value", 0))
    if discount_type == "percent":
        discount = subtotal * (discount_value / 100.0)
        max_discount = coupon.get("max_discount")
        if max_discount is not None:
            discount = min(discount, float(max_discount))
    else:
        discount = discount_value

    discount = round(min(max(0.0, discount), subtotal), 2)
    return coupon, discount, None


def build_cart_summary(db, user_id: ObjectId, coupon_code: str = "") -> tuple[dict, str | None]:
    cart_doc = db.carts.find_one({"user_id": user_id}) or {"items": []}
    raw_items = cart_doc.get("items", [])

    items = []
    subtotal = 0.0
    total_qty = 0

    for entry in raw_items:
        pid = entry.get("product_id")
        qty = int(entry.get("quantity", 0))
        if not pid or qty <= 0:
            continue
        product = db.products.find_one({"_id": pid, "is_active": True})
        if not product:
            continue
        unit_price = float(product.get("price", 0))
        stock = int(product.get("stock", 0))
        line_total = round(unit_price * qty, 2)
        subtotal += line_total
        total_qty += qty
        images = product.get("image_urls") or []
        items.append(
            {
                "product_id": str(product["_id"]),
                "name": product.get("name", ""),
                "sku": product.get("sku", ""),
                "series": product.get("series", ""),
                "scale": product.get("scale", "1:64"),
                "category_slug": product.get("category_slug", ""),
                "condition_note": product.get("condition_note", ""),
                "price": unit_price,
                "quantity": qty,
                "stock": stock,
                "in_stock": stock >= qty and stock > 0,
                "image_url": images[0] if images else "",
                "line_total": line_total,
            }
        )

    subtotal = round(subtotal, 2)
    coupon_doc, discount, coupon_error = evaluate_coupon(db, coupon_code, subtotal)

    taxable = max(0.0, subtotal - discount)
    tax = round(taxable * Config.TAX_RATE, 2) if subtotal > 0 else 0.0
    if subtotal == 0:
        shipping = 0.0
    elif taxable >= Config.FREE_SHIPPING_THRESHOLD:
        shipping = 0.0
    else:
        shipping = round(Config.FLAT_SHIPPING_FEE, 2)

    total = round(taxable + tax + shipping, 2)

    summary = {
        "items": items,
        "item_count": total_qty,
        "subtotal": subtotal,
        "discount": discount,
        "coupon_code": coupon_doc["code"] if coupon_doc else None,
        "tax_rate": Config.TAX_RATE,
        "tax": tax,
        "shipping": shipping,
        "free_shipping_threshold": Config.FREE_SHIPPING_THRESHOLD,
        "total": total,
        "currency": Config.CURRENCY,
    }
    return summary, coupon_error


@cart_bp.get("")
@auth_required
def get_cart():
    db = get_db()
    coupon_code = sanitize_text(request.args.get("coupon"), 40)
    summary, coupon_error = build_cart_summary(db, g.current_user["_id"], coupon_code)
    if coupon_error:
        summary["coupon_error"] = coupon_error
    return ok(summary)


@cart_bp.post("/items")
@auth_required
def add_item():
    body = request.get_json(silent=True) or {}
    pid = parse_object_id(body.get("product_id"))
    qty = safe_int(body.get("quantity"), 1)

    if not pid:
        return fail("Invalid product ID.", 400)
    if qty is None or qty < 1 or qty > 20:
        return fail("Quantity must be between 1 and 20.", 400)

    db = get_db()
    product = db.products.find_one({"_id": pid, "is_active": True})
    if not product:
        return fail("Product not found.", 404)

    stock = int(product.get("stock", 0))
    if stock <= 0:
        return fail("This Hot Wheels model is currently out of stock.", 400)

    cart_doc = db.carts.find_one({"user_id": g.current_user["_id"]})
    items = list(cart_doc.get("items", [])) if cart_doc else []

    found = False
    for item in items:
        if item.get("product_id") == pid:
            new_qty = int(item.get("quantity", 0)) + qty
            if new_qty > stock:
                return fail(f"Only {stock} unit(s) available in stock.", 400)
            if new_qty > 20:
                return fail("Maximum 20 units per model per order.", 400)
            item["quantity"] = new_qty
            found = True
            break

    if not found:
        if qty > stock:
            return fail(f"Only {stock} unit(s) available in stock.", 400)
        items.append({"product_id": pid, "quantity": qty})

    db.carts.update_one(
        {"user_id": g.current_user["_id"]},
        {"$set": {"items": items, "updated_at": datetime.now(timezone.utc)}},
        upsert=True,
    )

    summary, _ = build_cart_summary(db, g.current_user["_id"])
    return ok(summary, message=f"Added {product.get('name', 'item')} to cart.")


@cart_bp.patch("/items/<product_id>")
@auth_required
def update_item(product_id: str):
    pid = parse_object_id(product_id)
    if not pid:
        return fail("Invalid product ID.", 400)

    body = request.get_json(silent=True) or {}
    qty = safe_int(body.get("quantity"))
    if qty is None or qty < 0 or qty > 20:
        return fail("Quantity must be between 0 and 20.", 400)

    db = get_db()
    cart_doc = db.carts.find_one({"user_id": g.current_user["_id"]})
    if not cart_doc:
        return fail("Cart is empty.", 404)

    items = list(cart_doc.get("items", []))
    if qty == 0:
        items = [it for it in items if it.get("product_id") != pid]
    else:
        product = db.products.find_one({"_id": pid, "is_active": True})
        if not product:
            return fail("Product not found.", 404)
        stock = int(product.get("stock", 0))
        if qty > stock:
            return fail(f"Only {stock} unit(s) available in stock.", 400)
        updated = False
        for it in items:
            if it.get("product_id") == pid:
                it["quantity"] = qty
                updated = True
                break
        if not updated:
            items.append({"product_id": pid, "quantity": qty})

    db.carts.update_one(
        {"user_id": g.current_user["_id"]},
        {"$set": {"items": items, "updated_at": datetime.now(timezone.utc)}},
    )
    summary, _ = build_cart_summary(db, g.current_user["_id"])
    return ok(summary, message="Cart updated.")


@cart_bp.delete("/items/<product_id>")
@auth_required
def remove_item(product_id: str):
    pid = parse_object_id(product_id)
    if not pid:
        return fail("Invalid product ID.", 400)

    db = get_db()
    db.carts.update_one(
        {"user_id": g.current_user["_id"]},
        {
            "$pull": {"items": {"product_id": pid}},
            "$set": {"updated_at": datetime.now(timezone.utc)},
        },
    )
    summary, _ = build_cart_summary(db, g.current_user["_id"])
    return ok(summary, message="Item removed from cart.")


@cart_bp.delete("")
@auth_required
def clear_cart():
    db = get_db()
    db.carts.update_one(
        {"user_id": g.current_user["_id"]},
        {"$set": {"items": [], "updated_at": datetime.now(timezone.utc)}},
        upsert=True,
    )
    summary, _ = build_cart_summary(db, g.current_user["_id"])
    return ok(summary, message="Cart cleared.")
