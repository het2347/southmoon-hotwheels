from flask import Blueprint
from database import get_db
from utils.responses import ok, fail

categories_bp = Blueprint("categories", __name__, url_prefix="/api/categories")


@categories_bp.get("")
def list_categories():
    db = get_db()
    docs = list(db.categories.find({"is_active": True}).sort("sort_order", 1))
    for doc in docs:
        doc["product_count"] = db.products.count_documents(
            {"category_slug": doc.get("slug"), "is_active": True}
        )
    return ok(docs)


@categories_bp.get("/<slug>")
def get_category(slug: str):
    db = get_db()
    doc = db.categories.find_one({"slug": slug, "is_active": True})
    if not doc:
        return fail("Collection not found.", 404)
    doc["product_count"] = db.products.count_documents(
        {"category_slug": doc.get("slug"), "is_active": True}
    )
    return ok(doc)
