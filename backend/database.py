from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.database import Database
from config import Config

_client = None
_db: Database | None = None


def get_client():
    global _client
    if _client is None:
        if Config.USE_MONGOMOCK:
            import mongomock
            _client = mongomock.MongoClient()
        else:
            _client = MongoClient(
                Config.MONGODB_URI,
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=5000,
            )
    return _client


def get_db() -> Database:
    global _db
    if _db is None:
        _db = get_client()[Config.DATABASE_NAME]
    return _db


def ensure_indexes(db: Database | None = None) -> None:
    database = db if db is not None else get_db()

    # Users
    database.users.create_index([("email", ASCENDING)], unique=True)
    database.users.create_index([("role", ASCENDING)])

    # Categories (Hot Wheels collections)
    database.categories.create_index([("slug", ASCENDING)], unique=True)
    database.categories.create_index([("is_active", ASCENDING)])

    # Products
    database.products.create_index([("sku", ASCENDING)], unique=True)
    database.products.create_index([("slug", ASCENDING)], unique=True)
    database.products.create_index([("category_slug", ASCENDING), ("is_active", ASCENDING)])
    database.products.create_index([("price", ASCENDING)])
    database.products.create_index([("scale", ASCENDING)])
    database.products.create_index([("series", ASCENDING)])
    database.products.create_index([("stock", ASCENDING)])
    database.products.create_index([("created_at", DESCENDING)])
    if not Config.USE_MONGOMOCK:
        database.products.create_index(
            [("name", "text"), ("manufacturer", "text"), ("series", "text"), ("description", "text")]
        )

    # Carts & Wishlists
    database.carts.create_index([("user_id", ASCENDING)], unique=True)
    database.wishlists.create_index([("user_id", ASCENDING)], unique=True)

    # Addresses
    database.addresses.create_index([("user_id", ASCENDING)])

    # Coupons
    database.coupons.create_index([("code", ASCENDING)], unique=True)
    database.coupons.create_index([("is_active", ASCENDING)])

    # Orders
    database.orders.create_index([("order_number", ASCENDING)], unique=True)
    database.orders.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    database.orders.create_index([("order_status", ASCENDING)])
    database.orders.create_index([("payment_status", ASCENDING)])
    database.orders.create_index([("razorpay_order_id", ASCENDING)], sparse=True)

    # Payments & Webhooks (idempotency)
    database.payments.create_index([("provider_order_id", ASCENDING)], sparse=True)
    database.payments.create_index([("provider_payment_id", ASCENDING)], unique=True, sparse=True)
    database.webhook_events.create_index([("event_id", ASCENDING)], unique=True)

    # OTP Verifications
    database.otp_verifications.create_index([("email", ASCENDING), ("purpose", ASCENDING)])
    database.otp_verifications.create_index([("expires_at", ASCENDING)], expireAfterSeconds=3600)

    # Reviews & Newsletter
    database.reviews.create_index([("product_id", ASCENDING), ("created_at", DESCENDING)])
    database.reviews.create_index([("user_id", ASCENDING), ("product_id", ASCENDING)], unique=True)
    database.newsletter_subscribers.create_index([("email", ASCENDING)], unique=True)


def check_connection() -> bool:
    if Config.USE_MONGOMOCK:
        return True
    try:
        get_client().admin.command("ping")
        return True
    except Exception:
        return False
