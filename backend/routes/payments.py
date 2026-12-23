from datetime import datetime, timezone
from flask import Blueprint, request, g

from database import get_db
from services.razorpay_service import verify_payment_signature, verify_webhook_signature
from utils.responses import ok, fail
from utils.security import auth_required
from utils.validation import parse_object_id

payments_bp = Blueprint("payments", __name__, url_prefix="/api/payments")


def _mark_order_paid(db, order_doc: dict, provider_order_id: str, provider_payment_id: str, source: str) -> None:
    """Idempotently mark an order as paid, reserve stock, increment coupon usage, and clear cart."""
    now = datetime.now(timezone.utc)
    if order_doc.get("payment_status") == "paid":
        return

    # Atomic stock deduction if not yet reserved
    if not order_doc.get("stock_reserved"):
        for item in order_doc.get("items_snapshot", []):
            pid = parse_object_id(item.get("product_id"))
            qty = int(item.get("quantity", 0))
            if pid and qty > 0:
                db.products.update_one(
                    {"_id": pid, "stock": {"$gte": qty}},
                    {"$inc": {"stock": -qty, "sold_count": qty}},
                )

    # Increment coupon usage once
    coupon_code = order_doc.get("coupon_code")
    if coupon_code:
        db.coupons.update_one({"code": coupon_code}, {"$inc": {"used_count": 1}})

    # Update order
    db.orders.update_one(
        {"_id": order_doc["_id"]},
        {
            "$set": {
                "payment_status": "paid",
                "order_status": "processing",
                "stock_reserved": True,
                "razorpay_order_id": provider_order_id,
                "razorpay_payment_id": provider_payment_id,
                "paid_at": now,
                "updated_at": now,
            },
            "$push": {
                "status_history": {
                    "status": "processing",
                    "note": f"Payment verified ({source}). Preparing your Hot Wheels order.",
                    "at": now,
                }
            },
        },
    )

    # Upsert payment record idempotently
    db.payments.update_one(
        {"provider_order_id": provider_order_id},
        {
            "$set": {
                "order_id": order_doc["_id"],
                "user_id": order_doc["user_id"],
                "provider": "razorpay",
                "provider_payment_id": provider_payment_id,
                "amount": order_doc.get("total", 0),
                "status": "captured",
                "verified_via": source,
                "verified_at": now,
                "updated_at": now,
            },
            "$setOnInsert": {"created_at": now},
        },
        upsert=True,
    )

    # Clear customer cart after confirmed payment
    db.carts.update_one(
        {"user_id": order_doc["user_id"]},
        {"$set": {"items": [], "updated_at": now}},
    )


@payments_bp.post("/verify")
@auth_required
def verify_payment():
    body = request.get_json(silent=True) or {}
    order_id = body.get("order_id")
    razorpay_order_id = body.get("razorpay_order_id", "")
    razorpay_payment_id = body.get("razorpay_payment_id", "")
    razorpay_signature = body.get("razorpay_signature", "")

    oid = parse_object_id(order_id)
    if not oid:
        return fail("Invalid order ID.", 400)

    db = get_db()
    order = db.orders.find_one({"_id": oid, "user_id": g.current_user["_id"]})
    if not order:
        return fail("Order not found.", 404)

    if order.get("payment_status") == "paid":
        return ok(order, message="Payment already verified.")

    if order.get("razorpay_order_id") and order["razorpay_order_id"] != razorpay_order_id:
        return fail("Payment order mismatch.", 400, code="ORDER_MISMATCH")

    if not verify_payment_signature(razorpay_order_id, razorpay_payment_id, razorpay_signature):
        db.orders.update_one(
            {"_id": oid},
            {"$set": {"payment_status": "failed", "updated_at": datetime.now(timezone.utc)}},
        )
        return fail("Invalid payment signature. Order was not marked as paid.", 400, code="BAD_SIGNATURE")

    _mark_order_paid(db, order, razorpay_order_id, razorpay_payment_id, source="checkout_signature")
    updated = db.orders.find_one({"_id": oid})
    return ok(updated, message="Payment verified! Your order is confirmed.")


@payments_bp.post("/webhook")
def razorpay_webhook():
    raw_body = request.get_data(cache=True)
    signature = request.headers.get("X-Razorpay-Signature", "")
    if not verify_webhook_signature(raw_body, signature):
        return fail("Invalid webhook signature.", 400)

    payload = request.get_json(silent=True) or {}
    event_type = payload.get("event", "")
    event_id = (
        request.headers.get("X-Razorpay-Event-Id")
        or f"{event_type}:{payload.get('created_at', '')}"
    )

    db = get_db()
    # Idempotency check
    existing_event = db.webhook_events.find_one({"event_id": event_id})
    if existing_event:
        return ok({"duplicate": True}, message="Webhook already processed.")

    db.webhook_events.insert_one(
        {
            "event_id": event_id,
            "event_type": event_type,
            "received_at": datetime.now(timezone.utc),
        }
    )

    payment_entity = (
        payload.get("payload", {}).get("payment", {}).get("entity", {})
    )
    rp_order_id = payment_entity.get("order_id")
    rp_payment_id = payment_entity.get("id")

    if event_type in {"payment.captured", "order.paid"} and rp_order_id:
        order = db.orders.find_one({"razorpay_order_id": rp_order_id})
        if order:
            _mark_order_paid(db, order, rp_order_id, rp_payment_id or "", source="webhook")
    elif event_type == "payment.failed" and rp_order_id:
        order = db.orders.find_one({"razorpay_order_id": rp_order_id})
        if order and order.get("payment_status") != "paid":
            db.orders.update_one(
                {"_id": order["_id"]},
                {"$set": {"payment_status": "failed", "updated_at": datetime.now(timezone.utc)}},
            )

    return ok({"received": True})
