from flask import Flask
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from config import Config
from database import check_connection, ensure_indexes
from routes.auth import auth_bp
from routes.categories import categories_bp
from routes.products import products_bp
from routes.cart import cart_bp
from routes.wishlist import wishlist_bp
from routes.addresses import addresses_bp
from routes.coupons import coupons_bp
from routes.orders import orders_bp
from routes.payments import payments_bp
from routes.admin import admin_bp
from routes.newsletter import newsletter_bp
from routes.feedback import feedback_bp
from utils.responses import ok, fail


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = Config.SECRET_KEY
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB upload limit

    CORS(
        app,
        origins=Config.FRONTEND_ORIGINS,
        supports_credentials=True,
        allow_headers=["Content-Type", "Authorization"],
        methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    )

    # Register API blueprints
    for bp in [
        auth_bp,
        categories_bp,
        products_bp,
        cart_bp,
        wishlist_bp,
        addresses_bp,
        coupons_bp,
        orders_bp,
        payments_bp,
        admin_bp,
        newsletter_bp,
        feedback_bp,
    ]:
        app.register_blueprint(bp)

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if Config.IS_PRODUCTION:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    @app.get("/api/health")
    def health():
        db_ok = check_connection()
        return ok(
            {
                "service": "southmoon-hotwheels-api",
                "status": "ok" if db_ok else "degraded",
                "database_connected": db_ok,
                "environment": Config.FLASK_ENV,
            },
            status=200 if db_ok else 503,
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        return fail(err.description or "Request error.", err.code or 400)

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):
        app.logger.exception("Unhandled server error: %s", err)
        return fail("An internal server error occurred.", 500)

    # Ensure indexes gracefully on startup when MongoDB is reachable
    if check_connection():
        try:
            ensure_indexes()
            if Config.USE_MONGOMOCK:
                from database import get_db
                if get_db().categories.count_documents({}) == 0:
                    import seed
                    seed.run()
        except Exception as exc:
            app.logger.warning("Index creation skipped on startup: %s", exc)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=Config.PORT, debug=not Config.IS_PRODUCTION, use_reloader=False)
