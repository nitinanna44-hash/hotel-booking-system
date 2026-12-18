"""Blissful Abodes – Flask Application Entry Point."""

from __future__ import annotations

import os
from flask import Flask, render_template, session
from flask_wtf.csrf import CSRFProtect

from config import Config
from routes.admin import admin_bp
from routes.auth import auth_bp
from routes.bookings import bookings_bp
from routes.guest import guest_bp
from routes.rooms import rooms_bp
from routes.staff import staff_bp
from services.dynamodb_service import db_service
from services.seed_service import seed_all_if_empty

csrf = CSRFProtect()


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    csrf.init_app(app)

    # Register modular blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(rooms_bp)
    app.register_blueprint(bookings_bp)
    app.register_blueprint(guest_bp)
    app.register_blueprint(staff_bp)
    app.register_blueprint(admin_bp)

    @app.context_processor
    def inject_globals():
        return {
            "app_name": Config.APP_NAME,
            "tagline": Config.TAGLINE,
            "hotel_address": Config.HOTEL_ADDRESS,
            "hotel_phone": Config.HOTEL_PHONE,
            "hotel_email": Config.HOTEL_EMAIL,
            "currency": Config.CURRENCY_SYMBOL,
            "current_user_name": session.get("user_name"),
            "current_user_role": session.get("role"),
            "is_authenticated": bool(session.get("user_id")),
        }

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("404.html"), 404

    @app.errorhandler(500)
    def server_error(_err):
        return render_template("500.html"), 500

    @app.route("/health")
    def health():
        return {"status": "ok", "database": db_service.health_check()}, 200

    # Initialize seed data (105 rooms, demo accounts, staff, bookings, content)
    with app.app_context():
        seed_all_if_empty()

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_ENV", "development") == "development"
    app.run(host="0.0.0.0", port=port, debug=debug)
