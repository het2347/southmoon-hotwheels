import secrets
from datetime import datetime, timedelta, timezone
from flask import Blueprint, request, g

from config import Config
from database import get_db
from routes.cart import build_cart_summary, evaluate_coupon
from services.razorpay_service import create_razorpay_order, is_razorpay_configured
from utils.responses import ok, fail
from utils.security import auth_required
from utils.validation import parse_object_id, sanitize_text, is_valid_phone

orders_bp = Blueprint("orders", __name__, url_prefix="/api")

CANCELLABLE_STATUSES = {"pending", "processing"}


def _generate_order_number() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    token = secrets.token_hex(3).upper()
    return f"SM-{stamp}-{token}"


def _resolve_address(db, user_id, body: dict) -> tuple[dict | None, str | None]:
    address_id = body.get("address_id")
    if address_id:
        oid = parse_object_id(address_id)
        if not oid:
            return None, "Invalid address ID."
        doc = db.addresses.find_one({"_id": oid, "user_id": user_id})
        if not doc:
            return None, "Selected address not found."
        return {
            "label": doc.get("label", "Home"),
            "recipient_name": doc.get("recipient_name", ""),
            "phone": doc.get("phone", ""),
            "address_line1": doc.get("address_line1", ""),
            "address_line2": doc.get("address_line2", ""),
            "city": doc.get("city", ""),
            "state": doc.get("state", ""),
            "postal_code": doc.get("postal_code", ""),
            "country": doc.get("country", "India"),
        }, None

    raw = body.get("address") or {}
    addr = {
        "label": sanitize_text(raw.get("label") or "Delivery", 30),
        "recipient_name": sanitize_text(raw.get("recipient_name"), 100),
        "phone": sanitize_text(raw.get("phone"), 20),
        "address_line1": sanitize_text(raw.get("address_line1"), 200),
        "address_line2": sanitize_text(raw.get("address_line2"), 200),
        "city": sanitize_text(raw.get("city"), 80),
        "state": sanitize_text(raw.get("state"), 80),
        "postal_code": sanitize_text(raw.get("postal_code"), 20),
        "country": sanitize_text(raw.get("country") or "India", 60),
    }
    if (
        len(addr["recipient_name"]) < 2
        or not is_valid_phone(addr["phone"])
        or len(addr["address_line1"]) < 5
        or len(addr["city"]) < 2
        or len(addr["state"]) < 2
        or len(addr["postal_code"]) < 4
    ):
        return None, "Please select a saved address or complete all required delivery fields."
    return addr, None


def restore_order_stock(db, order_doc: dict) -> None:
    for item in order_doc.get("items_snapshot", []):
        pid = parse_object_id(item.get("product_id"))
        qty = int(item.get("quantity", 0))
        if pid and qty > 0:
            db.products.update_one(
                {"_id": pid},
                {"$inc": {"stock": qty, "sold_count": -qty}},
            )


@orders_bp.post("/checkout/create-order")
@auth_required
def create_order():
    db = get_db()
    user = g.current_user
    body = request.get_json(silent=True) or {}

    address_snapshot, addr_err = _resolve_address(db, user["_id"], body)
    if addr_err:
        return fail(addr_err, 400)

    coupon_code = sanitize_text(body.get("coupon_code"), 40).upper()
    summary, coupon_err = build_cart_summary(db, user["_id"], coupon_code)
    if coupon_code and coupon_err:
        return fail(coupon_err, 400)

    if not summary["items"]:
        return fail("Your cart is empty.", 400)

    # Re-check stock strictly before order creation
    for item in summary["items"]:
        if item["stock"] < item["quantity"]:
            return fail(
                f"Insufficient stock for {item['name']} (only {item['stock']} available).",
                400,
                code="OUT_OF_STOCK",
            )

    order_number = _generate_order_number()
    now = datetime.now(timezone.utc)
    total_amount = summary["total"]

    payment_method = sanitize_text(body.get("payment_method") or "razorpay", 30).lower()
    if payment_method not in {"razorpay", "cod", "upi"}:
        payment_method = "razorpay"
    upi_id = sanitize_text(body.get("upi_id"), 100)
    if payment_method == "upi" and ("@" not in upi_id or len(upi_id) < 5):
        return fail("Please enter a valid UPI ID (e.g. name@upi).", 400)

    # Create Razorpay order only when Razorpay is chosen and configured
    razorpay_order = None
    if payment_method == "razorpay" and is_razorpay_configured():
        try:
            razorpay_order = create_razorpay_order(
                amount_inr=total_amount,
                receipt=order_number,
                notes={"order_number": order_number, "user_id": str(user["_id"])},
            )
        except Exception:
            return fail("Unable to initialize payment gateway right now. Please try again.", 502)

    items_snapshot = [
        {
            "product_id": it["product_id"],
            "name": it["name"],
            "sku": it["sku"],
            "series": it["series"],
            "scale": it["scale"],
            "condition_note": it["condition_note"],
            "price": it["price"],
            "quantity": it["quantity"],
            "image_url": it["image_url"],
            "line_total": it["line_total"],
        }
        for it in summary["items"]
    ]

    is_offline_confirmed = payment_method in {"cod", "upi"}
    initial_order_status = "processing" if is_offline_confirmed else "pending"
    initial_payment_status = (
        "cod_pending" if payment_method == "cod" else ("upi_pending" if payment_method == "upi" else "pending")
    )
    history_note = (
        "Order confirmed (Cash on Delivery). Preparing your Hot Wheels package."
        if payment_method == "cod"
        else (
            f"Order confirmed (UPI: {upi_id}). Preparing your Hot Wheels package."
            if payment_method == "upi"
            else "Order created, awaiting payment confirmation."
        )
    )

    order_doc = {
        "order_number": order_number,
        "user_id": user["_id"],
        "user_email": user.get("email", ""),
        "user_name": user.get("name", ""),
        "items_snapshot": items_snapshot,
        "address_snapshot": address_snapshot,
        "notes": sanitize_text(body.get("notes"), 300),
        "subtotal": summary["subtotal"],
        "discount": summary["discount"],
        "coupon_code": summary["coupon_code"],
        "tax_rate": summary["tax_rate"],
        "tax": summary["tax"],
        "shipping": summary["shipping"],
        "total": total_amount,
        "currency": Config.CURRENCY,
        "payment_method": payment_method,
        "upi_id": upi_id if payment_method == "upi" else "",
        "order_status": initial_order_status,
        "payment_status": initial_payment_status,
        "expected_delivery_date": now + timedelta(days=5),
        "tracking_number": "",
        "tracking_carrier": "",
        "razorpay_order_id": razorpay_order["id"] if razorpay_order else None,
        "stock_reserved": is_offline_confirmed,
        "status_history": [
            {"status": initial_order_status, "note": history_note, "at": now}
        ],
        "created_at": now,
        "updated_at": now,
    }

    res = db.orders.insert_one(order_doc)
    order_doc["_id"] = res.inserted_id

    if is_offline_confirmed:
        # Reserve stock, increment coupon usage, and clear cart immediately
        for item in summary["items"]:
            pid = parse_object_id(item.get("product_id"))
            qty = int(item.get("quantity", 0))
            if pid and qty > 0:
                db.products.update_one(
                    {"_id": pid, "stock": {"$gte": qty}},
                    {"$inc": {"stock": -qty, "sold_count": qty}},
                )
        if summary["coupon_code"]:
            db.coupons.update_one({"code": summary["coupon_code"]}, {"$inc": {"used_count": 1}})
        db.carts.update_one(
            {"user_id": user["_id"]},
            {"$set": {"items": [], "updated_at": now}},
        )

    if razorpay_order:
        db.payments.insert_one(
            {
                "order_id": res.inserted_id,
                "user_id": user["_id"],
                "provider": "razorpay",
                "provider_order_id": razorpay_order["id"],
                "provider_payment_id": None,
                "amount": total_amount,
                "currency": Config.CURRENCY,
                "status": "created",
                "created_at": now,
                "updated_at": now,
            }
        )

    payload = {
        "order": order_doc,
        "payment": {
            "method": payment_method,
            "provider": payment_method,
            "confirmed": is_offline_confirmed,
            "configured": is_razorpay_configured(),
            "key_id": Config.RAZORPAY_KEY_ID if (payment_method == "razorpay" and is_razorpay_configured()) else None,
            "razorpay_order_id": razorpay_order["id"] if razorpay_order else None,
            "amount_paise": int(round(total_amount * 100)),
            "currency": Config.CURRENCY,
            "prefill": {
                "name": address_snapshot["recipient_name"] or user.get("name", ""),
                "email": user.get("email", ""),
                "contact": address_snapshot["phone"] or user.get("phone", ""),
            },
        },
    }
    return ok(
        payload,
        message=(
            f"Order {order_number} confirmed!"
            if is_offline_confirmed
            else "Order created. Complete payment to confirm your Hot Wheels order."
        ),
        status=201,
    )


@orders_bp.get("/orders")
@auth_required
def list_my_orders():
    db = get_db()
    docs = list(db.orders.find({"user_id": g.current_user["_id"]}).sort("created_at", -1))
    return ok(docs)


@orders_bp.get("/orders/<order_id>")
@auth_required
def get_my_order(order_id: str):
    oid = parse_object_id(order_id)
    db = get_db()
    query = {"user_id": g.current_user["_id"]}
    if oid:
        query["_id"] = oid
    else:
        query["order_number"] = order_id

    order = db.orders.find_one(query)
    if not order:
        return fail("Order not found.", 404)
    return ok(order)


@orders_bp.post("/orders/<order_id>/cancel")
@auth_required
def cancel_my_order(order_id: str):
    oid = parse_object_id(order_id)
    if not oid:
        return fail("Invalid order ID.", 400)

    db = get_db()
    order = db.orders.find_one({"_id": oid, "user_id": g.current_user["_id"]})
    if not order:
        return fail("Order not found.", 404)

    current_status = order.get("order_status", "pending")
    if current_status not in CANCELLABLE_STATUSES:
        return fail(
            f"Orders in '{current_status}' status cannot be cancelled online. Please contact support.",
            400,
        )

    now = datetime.now(timezone.utc)
    if order.get("stock_reserved"):
        restore_order_stock(db, order)

    db.orders.update_one(
        {"_id": oid},
        {
            "$set": {
                "order_status": "cancelled",
                "payment_status": "refund_pending"
                if order.get("payment_status") == "paid"
                else "cancelled",
                "stock_reserved": False,
                "updated_at": now,
            },
            "$push": {
                "status_history": {
                    "status": "cancelled",
                    "note": "Cancelled by customer.",
                    "at": now,
                }
            },
        },
    )
    updated = db.orders.find_one({"_id": oid})
    return ok(updated, message="Order cancelled.")
