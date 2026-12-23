import re
from datetime import datetime, timezone
from flask import Blueprint, request, g

from database import get_db
from utils.responses import ok, fail
from utils.security import auth_required
from utils.validation import parse_object_id, safe_float, safe_int, sanitize_text

products_bp = Blueprint("products", __name__, url_prefix="/api/products")


@products_bp.get("")
def list_products():
    db = get_db()
    query: dict = {"is_active": True}

    search = sanitize_text(request.args.get("search") or request.args.get("q"), 100)
    if search:
        escaped = re.escape(search)
        query["$or"] = [
            {"name": {"$regex": escaped, "$options": "i"}},
            {"manufacturer": {"$regex": escaped, "$options": "i"}},
            {"series": {"$regex": escaped, "$options": "i"}},
            {"description": {"$regex": escaped, "$options": "i"}},
            {"sku": {"$regex": escaped, "$options": "i"}},
            {"tags": {"$regex": escaped, "$options": "i"}},
        ]

    category = sanitize_text(request.args.get("category") or request.args.get("collection"), 60)
    if category and category != "all":
        query["category_slug"] = category

    series = sanitize_text(request.args.get("series"), 80)
    if series and series != "all":
        query["series"] = {"$regex": f"^{re.escape(series)}$", "$options": "i"}

    scale = sanitize_text(request.args.get("scale"), 30)
    if scale and scale != "all":
        query["scale"] = scale

    in_stock = request.args.get("in_stock")
    if in_stock in {"true", "1", "yes"}:
        query["stock"] = {"$gt": 0}

    featured = request.args.get("featured")
    if featured in {"true", "1", "yes"}:
        query["is_featured"] = True

    is_new = request.args.get("new_arrival")
    if is_new in {"true", "1", "yes"}:
        query["is_new_arrival"] = True

    min_price = safe_float(request.args.get("min_price"))
    max_price = safe_float(request.args.get("max_price"))
    if min_price is not None or max_price is not None:
        price_filter = {}
        if min_price is not None:
            price_filter["$gte"] = max(0.0, min_price)
        if max_price is not None:
            price_filter["$lte"] = max(0.0, max_price)
        query["price"] = price_filter

    sort_key = request.args.get("sort", "newest")
    sort_map = {
        "newest": [("created_at", -1)],
        "price_asc": [("price", 1)],
        "price_desc": [("price", -1)],
        "name_asc": [("name", 1)],
        "popular": [("sold_count", -1), ("created_at", -1)],
        "rating": [("rating_avg", -1), ("sold_count", -1)],
    }
    sort_spec = sort_map.get(sort_key, sort_map["newest"])

    page = max(1, safe_int(request.args.get("page"), 1) or 1)
    limit = min(48, max(1, safe_int(request.args.get("limit"), 12) or 12))
    skip = (page - 1) * limit

    total = db.products.count_documents(query)
    items = list(db.products.find(query).sort(sort_spec).skip(skip).limit(limit))

    available_scales = sorted([s for s in db.products.distinct("scale", {"is_active": True}) if s])
    available_series = sorted([s for s in db.products.distinct("series", {"is_active": True}) if s])

    return ok(
        items,
        meta={
            "page": page,
            "limit": limit,
            "total": total,
            "total_pages": max(1, (total + limit - 1) // limit),
            "has_more": skip + len(items) < total,
            "facets": {"scales": available_scales, "series": available_series},
        },
    )


@products_bp.get("/<product_id>")
def get_product(product_id: str):
    db = get_db()
    oid = parse_object_id(product_id)
    if oid:
        product = db.products.find_one({"_id": oid, "is_active": True})
    else:
        product = db.products.find_one({"slug": product_id, "is_active": True})

    if not product:
        return fail("Hot Wheels product not found.", 404)

    related = list(
        db.products.find(
            {
                "_id": {"$ne": product["_id"]},
                "category_slug": product.get("category_slug"),
                "is_active": True,
            }
        )
        .sort("sold_count", -1)
        .limit(4)
    )

    reviews = list(
        db.reviews.find({"product_id": product["_id"]}).sort("created_at", -1).limit(20)
    )

    return ok({"product": product, "related": related, "reviews": reviews})


@products_bp.post("/<product_id>/reviews")
@auth_required
def add_review(product_id: str):
    oid = parse_object_id(product_id)
    if not oid:
        return fail("Invalid product ID.", 400)

    db = get_db()
    product = db.products.find_one({"_id": oid, "is_active": True})
    if not product:
        return fail("Product not found.", 404)

    body = request.get_json(silent=True) or {}
    rating = safe_int(body.get("rating"))
    comment = sanitize_text(body.get("comment"), 1000)

    if rating is None or rating < 1 or rating > 5:
        return fail("Rating must be between 1 and 5.", 400)
    if len(comment) < 3:
        return fail("Please write a short review (at least 3 characters).", 400)

    now = datetime.now(timezone.utc)
    db.reviews.update_one(
        {"product_id": oid, "user_id": g.current_user["_id"]},
        {
            "$set": {
                "user_name": g.current_user.get("name", "Collector"),
                "rating": rating,
                "comment": comment,
                "updated_at": now,
            },
            "$setOnInsert": {"created_at": now},
        },
        upsert=True,
    )

    # Recalculate rating average
    pipeline = [
        {"$match": {"product_id": oid}},
        {"$group": {"_id": "$product_id", "avg": {"$avg": "$rating"}, "count": {"$sum": 1}}},
    ]
    agg = list(db.reviews.aggregate(pipeline))
    if agg:
        db.products.update_one(
            {"_id": oid},
            {
                "$set": {
                    "rating_avg": round(float(agg[0]["avg"]), 1),
                    "review_count": int(agg[0]["count"]),
                }
            },
        )

    return ok(message="Thank you for your review!", status=201)
