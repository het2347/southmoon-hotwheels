import hashlib
import hmac
from config import Config


def is_razorpay_configured() -> bool:
    return bool(Config.RAZORPAY_KEY_ID and Config.RAZORPAY_KEY_SECRET)


def get_client():
    import razorpay
    return razorpay.Client(auth=(Config.RAZORPAY_KEY_ID, Config.RAZORPAY_KEY_SECRET))


def create_razorpay_order(amount_inr: float, receipt: str, notes: dict | None = None) -> dict:
    """Create a Razorpay order (amount in paise). Returns order dict with key_id."""
    if not is_razorpay_configured():
        raise RuntimeError("Razorpay credentials are not configured.")

    amount_paise = int(round(float(amount_inr) * 100))
    client = get_client()
    order = client.order.create(
        {
            "amount": amount_paise,
            "currency": Config.CURRENCY,
            "receipt": receipt[:40],
            "notes": notes or {},
        }
    )
    return order


def verify_payment_signature(razorpay_order_id: str, razorpay_payment_id: str, razorpay_signature: str) -> bool:
    if not is_razorpay_configured():
        return False
    if not (razorpay_order_id and razorpay_payment_id and razorpay_signature):
        return False
    body = f"{razorpay_order_id}|{razorpay_payment_id}".encode("utf-8")
    expected = hmac.new(
        Config.RAZORPAY_KEY_SECRET.encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, razorpay_signature)


def verify_webhook_signature(raw_body: bytes, signature: str) -> bool:
    if not Config.RAZORPAY_WEBHOOK_SECRET or not signature:
        return False
    expected = hmac.new(
        Config.RAZORPAY_WEBHOOK_SECRET.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)
