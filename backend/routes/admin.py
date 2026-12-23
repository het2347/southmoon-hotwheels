from datetime import datetime, timezone
from flask import Blueprint, request

from database import get_db
from routes.orders import restore_order_stock
from services.cloudinary_service import upload_product_image, is_cloudinary_configured
from utils.responses import ok, fail
from utils.security import admin_required
from utils.validation import parse_object_id, sanitize_text, safe_float, safe_int, slugify

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")

VALID_ORDER_STATUSES = {
    "pending",
    "processing",
    "packed",
    "shipped",
    "out_for_delivery",
    "delivered",
    "cancelled",
}


# ------------------------------------------------------------------
# Analytics
# ------------------------------------------------------------------
@admin_bp.get("/analytics")
@admin_required
def analytics():
    db = get_db()
    total_orders = db.orders.count_documents({})
    pending_orders = db.orders.count_documents(
        {"order_status": {"$in": ["pending", "processing", "packed"]}}
    )
    total_products = db.products.count_documents({"is_active": True})
    total_customers = db.users.count_documents({"role": "customer"})
    low_stock_products = list(
        db.products.find({"is_active": True, "stock": {"$lte": 5}})
        .sort("stock", 1)
        .limit(10)
    )

    revenue_pipeline = [
        {"$match": {"payment_status": "paid"}},
        {"$group": {"_id": None, "total": {"$sum": "$total"}, "count": {"$sum": 1}}},
    ]
    rev_res = list(db.orders.aggregate(revenue_pipeline))
    total_revenue = round(float(rev_res[0]["total"]), 2) if rev_res else 0.0
    paid_orders = int(rev_res[0]["count"]) if rev_res else 0

    recent_orders = list(db.orders.find({}).sort("created_at", -1).limit(8))

    return ok(
        {
            "total_revenue": total_revenue,
            "total_orders": total_orders,
            "paid_orders": paid_orders,
            "pending_orders": pending_orders,
            "total_products": total_products,
            "total_customers": total_customers,
            "low_stock_count": len(low_stock_products),
            "low_stock_products": low_stock_products,
            "recent_orders": recent_orders,
        }
    )


# ------------------------------------------------------------------
# Products CRUD
# ------------------------------------------------------------------
@admin_bp.get("/products")
@admin_required
def admin_list_products():
    db = get_db()
    docs = list(db.products.find({}).sort("created_at", -1))
    return ok(docs)


@admin_bp.post("/products")
@admin_required
def admin_create_product():
    body = request.get_json(silent=True) or {}
    name = sanitize_text(body.get("name"), 140)
    sku = sanitize_text(body.get("sku"), 50).upper()
    category_slug = sanitize_text(body.get("category_slug"), 60)
    price = safe_float(body.get("price"))
    stock = safe_int(body.get("stock"))

    errors = {}
    if len(name) < 2:
        errors["name"] = "Model name is required."
    if not sku:
        errors["sku"] = "SKU is required."
    if not category_slug:
        errors["category_slug"] = "Hot Wheels collection is required."
    if price is None or price <= 0:
        errors["price"] = "Price must be greater than 0."
    if stock is None or stock < 0:
        errors["stock"] = "Stock must be 0 or greater."
    if errors:
        return fail("Please fix the product fields.", 400, errors=errors)

    db = get_db()
    if db.products.find_one({"sku": sku}):
        return fail("A product with this SKU already exists.", 409)

    base_slug = slugify(name)
    slug = base_slug
    counter = 1
    while db.products.find_one({"slug": slug}):
        counter += 1
        slug = f"{base_slug}-{counter}"

    raw_urls = body.get("image_urls") or []
    if isinstance(raw_urls, str):
        raw_urls = [u.strip() for u in raw_urls.splitlines() if u.strip()]
    image_urls = [sanitize_text(u, 500) for u in raw_urls if str(u).strip()]

    now = datetime.now(timezone.utc)
    doc = {
        "name": name,
        "slug": slug,
        "sku": sku,
        "category_slug": category_slug,
        "series": sanitize_text(body.get("series") or "HW Exotics", 80),
        "manufacturer": sanitize_text(body.get("manufacturer") or "Hot Wheels", 80),
        "scale": sanitize_text(body.get("scale") or "1:64", 20),
        "release_year": safe_int(body.get("release_year"), now.year) or now.year,
        "edition_details": sanitize_text(body.get("edition_details"), 160),
        "condition_note": sanitize_text(body.get("condition_note") or "Factory sealed card/blister", 200),
        "description": sanitize_text(body.get("description"), 2000),
        "price": round(float(price), 2),
        "compare_at_price": safe_float(body.get("compare_at_price")),
        "stock": int(stock),
        "image_urls": image_urls,
        "tags": [t.strip().lower() for t in (body.get("tags") or []) if str(t).strip()]
        if isinstance(body.get("tags"), list)
        else [],
        "is_featured": bool(body.get("is_featured", False)),
        "is_new_arrival": bool(body.get("is_new_arrival", True)),
        "is_active": bool(body.get("is_active", True)),
        "sold_count": 0,
        "rating_avg": 0.0,
        "review_count": 0,
        "created_at": now,
        "updated_at": now,
    }
    res = db.products.insert_one(doc)
    created = db.products.find_one({"_id": res.inserted_id})
    return ok(created, message="Hot Wheels product created.", status=201)


@admin_bp.patch("/products/<product_id>")
@admin_required
def admin_update_product(product_id: str):
    oid = parse_object_id(product_id)
    if not oid:
        return fail("Invalid product ID.", 400)

    db = get_db()
    existing = db.products.find_one({"_id": oid})
    if not existing:
        return fail("Product not found.", 404)

    body = request.get_json(silent=True) or {}
    updates: dict = {"updated_at": datetime.now(timezone.utc)}

    for field in [
        "name",
        "category_slug",
        "series",
        "manufacturer",
        "scale",
        "edition_details",
        "condition_note",
        "description",
    ]:
        if field in body:
            updates[field] = sanitize_text(body[field], 2000 if field == "description" else 200)

    if "sku" in body:
        sku = sanitize_text(body["sku"], 50).upper()
        if sku and sku != existing.get("sku"):
            if db.products.find_one({"sku": sku, "_id": {"$ne": oid}}):
                return fail("Another product already uses this SKU.", 409)
            updates["sku"] = sku

    if "price" in body:
        price = safe_float(body["price"])
        if price is None or price <= 0:
            return fail("Price must be greater than 0.", 400)
        updates["price"] = round(float(price), 2)

    if "compare_at_price" in body:
        val = safe_float(body["compare_at_price"])
        updates["compare_at_price"] = round(float(val), 2) if val else None

    if "stock" in body:
        stock = safe_int(body["stock"])
        if stock is None or stock < 0:
            return fail("Stock must be 0 or greater.", 400)
        updates["stock"] = int(stock)

    if "release_year" in body:
        ry = safe_int(body["release_year"])
        if ry:
            updates["release_year"] = ry

    if "image_urls" in body:
        raw_urls = body["image_urls"]
        if isinstance(raw_urls, str):
            raw_urls = [u.strip() for u in raw_urls.splitlines() if u.strip()]
        updates["image_urls"] = [sanitize_text(u, 500) for u in raw_urls if str(u).strip()]

    for flag in ["is_featured", "is_new_arrival", "is_active"]:
        if flag in body:
            updates[flag] = bool(body[flag])

    db.products.update_one({"_id": oid}, {"$set": updates})
    updated = db.products.find_one({"_id": oid})
    return ok(updated, message="Product updated.")


@admin_bp.delete("/products/<product_id>")
@admin_required
def admin_delete_product(product_id: str):
    oid = parse_object_id(product_id)
    if not oid:
        return fail("Invalid product ID.", 400)
    db = get_db()
    res = db.products.delete_one({"_id": oid})
    if res.deleted_count == 0:
        return fail("Product not found.", 404)
    return ok(message="Product deleted.")


@admin_bp.post("/upload-image")
@admin_required
def admin_upload_image():
    if not is_cloudinary_configured():
        return fail("Cloudinary is not configured. Paste a hosted HTTPS image URL instead.", 503)
    file = request.files.get("image")
    if not file:
        return fail("No image file provided.", 400)
    try:
        result = upload_product_image(file)
        return ok(result, message="Image uploaded to Cloudinary.")
    except Exception:
        return fail("Image upload failed.", 502)


# ------------------------------------------------------------------
# Categories (Hot Wheels Collections)
# ------------------------------------------------------------------
@admin_bp.get("/categories")
@admin_required
def admin_list_categories():
    db = get_db()
    return ok(list(db.categories.find({}).sort("sort_order", 1)))


@admin_bp.post("/categories")
@admin_required
def admin_create_category():
    body = request.get_json(silent=True) or {}
    name = sanitize_text(body.get("name"), 80)
    if len(name) < 2:
        return fail("Collection name is required.", 400)
    slug = slugify(body.get("slug") or name)
    db = get_db()
    if db.categories.find_one({"slug": slug}):
        return fail("A collection with this slug already exists.", 409)
    doc = {
        "name": name,
        "slug": slug,
        "description": sanitize_text(body.get("description"), 400),
        "image_url": sanitize_text(body.get("image_url"), 500),
        "sort_order": safe_int(body.get("sort_order"), 10) or 10,
        "is_active": bool(body.get("is_active", True)),
        "created_at": datetime.now(timezone.utc),
    }
    res = db.categories.insert_one(doc)
    return ok(db.categories.find_one({"_id": res.inserted_id}), message="Collection created.", status=201)


@admin_bp.patch("/categories/<cat_id>")
@admin_required
def admin_update_category(cat_id: str):
    oid = parse_object_id(cat_id)
    if not oid:
        return fail("Invalid collection ID.", 400)
    body = request.get_json(silent=True) or {}
    updates = {}
    for field in ["name", "description", "image_url"]:
        if field in body:
            updates[field] = sanitize_text(body[field], 500)
    if "sort_order" in body:
        updates["sort_order"] = safe_int(body["sort_order"], 10) or 10
    if "is_active" in body:
        updates["is_active"] = bool(body["is_active"])
    db = get_db()
    res = db.categories.update_one({"_id": oid}, {"$set": updates})
    if res.matched_count == 0:
        return fail("Collection not found.", 404)
    return ok(db.categories.find_one({"_id": oid}), message="Collection updated.")


# ------------------------------------------------------------------
# Coupons
# ------------------------------------------------------------------
@admin_bp.get("/coupons")
@admin_required
def admin_list_coupons():
    db = get_db()
    return ok(list(db.coupons.find({}).sort("created_at", -1)))


@admin_bp.post("/coupons")
@admin_required
def admin_create_coupon():
    body = request.get_json(silent=True) or {}
    code = sanitize_text(body.get("code"), 40).upper()
    discount_type = body.get("discount_type", "percent")
    discount_value = safe_float(body.get("discount_value"))

    if len(code) < 3:
        return fail("Coupon code must be at least 3 characters.", 400)
    if discount_type not in {"percent", "flat"}:
        return fail("Discount type must be 'percent' or 'flat'.", 400)
    if discount_value is None or discount_value <= 0:
        return fail("Discount value must be greater than 0.", 400)
    if discount_type == "percent" and discount_value > 90:
        return fail("Percentage discount cannot exceed 90%.", 400)

    expires_at = None
    if body.get("expires_at"):
        try:
            expires_at = datetime.fromisoformat(str(body["expires_at"]).replace("Z", "+00:00"))
        except ValueError:
            return fail("Invalid expiry date format.", 400)

    db = get_db()
    if db.coupons.find_one({"code": code}):
        return fail("Coupon code already exists.", 409)

    doc = {
        "code": code,
        "description": sanitize_text(body.get("description"), 200),
        "discount_type": discount_type,
        "discount_value": round(float(discount_value), 2),
        "min_order": round(max(0.0, safe_float(body.get("min_order"), 0.0) or 0.0), 2),
        "max_discount": safe_float(body.get("max_discount")),
        "usage_limit": safe_int(body.get("usage_limit")),
        "used_count": 0,
        "expires_at": expires_at,
        "is_active": bool(body.get("is_active", True)),
        "created_at": datetime.now(timezone.utc),
    }
    res = db.coupons.insert_one(doc)
    return ok(db.coupons.find_one({"_id": res.inserted_id}), message="Coupon created.", status=201)


@admin_bp.patch("/coupons/<coupon_id>")
@admin_required
def admin_update_coupon(coupon_id: str):
    oid = parse_object_id(coupon_id)
    if not oid:
        return fail("Invalid coupon ID.", 400)
    body = request.get_json(silent=True) or {}
    updates = {}
    if "is_active" in body:
        updates["is_active"] = bool(body["is_active"])
    if "usage_limit" in body:
        updates["usage_limit"] = safe_int(body["usage_limit"])
    if "min_order" in body:
        updates["min_order"] = round(max(0.0, safe_float(body["min_order"], 0.0) or 0.0), 2)
    db = get_db()
    res = db.coupons.update_one({"_id": oid}, {"$set": updates})
    if res.matched_count == 0:
        return fail("Coupon not found.", 404)
    return ok(db.coupons.find_one({"_id": oid}), message="Coupon updated.")


@admin_bp.delete("/coupons/<coupon_id>")
@admin_required
def admin_delete_coupon(coupon_id: str):
    oid = parse_object_id(coupon_id)
    if not oid:
        return fail("Invalid coupon ID.", 400)
    db = get_db()
    res = db.coupons.delete_one({"_id": oid})
    if res.deleted_count == 0:
        return fail("Coupon not found.", 404)
    return ok(message="Coupon deleted.")


# ------------------------------------------------------------------
# Orders
# ------------------------------------------------------------------
@admin_bp.get("/orders")
@admin_required
def admin_list_orders():
    db = get_db()
    status_filter = sanitize_text(request.args.get("status"), 30)
    query = {}
    if status_filter and status_filter != "all":
        query["order_status"] = status_filter
    docs = list(db.orders.find(query).sort("created_at", -1).limit(200))
    return ok(docs)


@admin_bp.patch("/orders/<order_id>")
@admin_required
def admin_update_order(order_id: str):
    oid = parse_object_id(order_id)
    if not oid:
        return fail("Invalid order ID.", 400)

    db = get_db()
    order = db.orders.find_one({"_id": oid})
    if not order:
        return fail("Order not found.", 404)

    body = request.get_json(silent=True) or {}
    new_status = sanitize_text(body.get("order_status"), 30)
    note = sanitize_text(body.get("note"), 200)
    now = datetime.now(timezone.utc)

    updates: dict = {"updated_at": now}
    if new_status:
        if new_status not in VALID_ORDER_STATUSES:
            return fail("Invalid order status.", 400)
        updates["order_status"] = new_status
        if new_status == "cancelled" and order.get("stock_reserved"):
            restore_order_stock(db, order)
            updates["stock_reserved"] = False
            if order.get("payment_status") == "paid":
                updates["payment_status"] = "refund_pending"

    if "tracking_number" in body:
        updates["tracking_number"] = sanitize_text(body["tracking_number"], 80)
    if "tracking_carrier" in body:
        updates["tracking_carrier"] = sanitize_text(body["tracking_carrier"], 80)

    update_ops: dict = {"$set": updates}
    if new_status and new_status != order.get("order_status"):
        update_ops["$push"] = {
            "status_history": {
                "status": new_status,
                "note": note or f"Order status updated to {new_status.replace('_', ' ').title()}.",
                "at": now,
            }
        }

    db.orders.update_one({"_id": oid}, update_ops)
    updated = db.orders.find_one({"_id": oid})
    return ok(updated, message="Order updated.")
