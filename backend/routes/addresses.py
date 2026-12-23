from datetime import datetime, timezone
from flask import Blueprint, request, g

from database import get_db
from utils.responses import ok, fail
from utils.security import auth_required
from utils.validation import parse_object_id, sanitize_text, is_valid_phone

addresses_bp = Blueprint("addresses", __name__, url_prefix="/api/addresses")


def _validate_address(body: dict) -> tuple[dict, dict]:
    data = {
        "label": sanitize_text(body.get("label") or "Home", 30),
        "recipient_name": sanitize_text(body.get("recipient_name"), 100),
        "phone": sanitize_text(body.get("phone"), 20),
        "address_line1": sanitize_text(body.get("address_line1"), 200),
        "address_line2": sanitize_text(body.get("address_line2"), 200),
        "city": sanitize_text(body.get("city"), 80),
        "state": sanitize_text(body.get("state"), 80),
        "postal_code": sanitize_text(body.get("postal_code"), 20),
        "country": sanitize_text(body.get("country") or "India", 60),
        "is_default": bool(body.get("is_default", False)),
    }
    errors = {}
    if len(data["recipient_name"]) < 2:
        errors["recipient_name"] = "Recipient name is required."
    if not is_valid_phone(data["phone"]):
        errors["phone"] = "Valid phone number is required."
    if len(data["address_line1"]) < 5:
        errors["address_line1"] = "Street address is required."
    if len(data["city"]) < 2:
        errors["city"] = "City is required."
    if len(data["state"]) < 2:
        errors["state"] = "State is required."
    if len(data["postal_code"]) < 4:
        errors["postal_code"] = "Postal code is required."
    return data, errors


@addresses_bp.get("")
@auth_required
def list_addresses():
    db = get_db()
    docs = list(
        db.addresses.find({"user_id": g.current_user["_id"]}).sort(
            [("is_default", -1), ("created_at", -1)]
        )
    )
    return ok(docs)


@addresses_bp.post("")
@auth_required
def create_address():
    body = request.get_json(silent=True) or {}
    data, errors = _validate_address(body)
    if errors:
        return fail("Please fix the address fields.", 400, errors=errors)

    db = get_db()
    user_id = g.current_user["_id"]
    existing_count = db.addresses.count_documents({"user_id": user_id})
    if existing_count == 0 or data["is_default"]:
        data["is_default"] = True
        db.addresses.update_many({"user_id": user_id}, {"$set": {"is_default": False}})

    now = datetime.now(timezone.utc)
    data["user_id"] = user_id
    data["created_at"] = now
    data["updated_at"] = now
    res = db.addresses.insert_one(data)
    created = db.addresses.find_one({"_id": res.inserted_id})
    return ok(created, message="Address saved.", status=201)


@addresses_bp.patch("/<address_id>")
@auth_required
def update_address(address_id: str):
    oid = parse_object_id(address_id)
    if not oid:
        return fail("Invalid address ID.", 400)

    db = get_db()
    user_id = g.current_user["_id"]
    existing = db.addresses.find_one({"_id": oid, "user_id": user_id})
    if not existing:
        return fail("Address not found.", 404)

    body = request.get_json(silent=True) or {}
    merged = {**existing, **body}
    data, errors = _validate_address(merged)
    if errors:
        return fail("Please fix the address fields.", 400, errors=errors)

    if data["is_default"]:
        db.addresses.update_many({"user_id": user_id}, {"$set": {"is_default": False}})

    data["updated_at"] = datetime.now(timezone.utc)
    db.addresses.update_one({"_id": oid, "user_id": user_id}, {"$set": data})
    updated = db.addresses.find_one({"_id": oid})
    return ok(updated, message="Address updated.")


@addresses_bp.delete("/<address_id>")
@auth_required
def delete_address(address_id: str):
    oid = parse_object_id(address_id)
    if not oid:
        return fail("Invalid address ID.", 400)

    db = get_db()
    user_id = g.current_user["_id"]
    res = db.addresses.delete_one({"_id": oid, "user_id": user_id})
    if res.deleted_count == 0:
        return fail("Address not found.", 404)
    return ok(message="Address deleted.")
