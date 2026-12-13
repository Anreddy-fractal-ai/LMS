import os
from datetime import timedelta

from flask import Flask, jsonify
from flask_jwt_extended import JWTManager

from .extensions import cache, db, jwt
from .logging_config import configure_logging
from .routes.auth import auth_bp
from .routes.leaves import leaves_bp


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)
    app.config.from_mapping(
        SECRET_KEY=os.getenv("API_SECRET_KEY"),
        JWT_SECRET_KEY=os.getenv("JWT_SECRET_KEY"),
        SQLALCHEMY_DATABASE_URI=os.getenv(
            "DATABASE_URL", "sqlite:///" + os.path.join(app.instance_path, "leaves.db")
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(minutes=30),
        CACHE_TYPE="SimpleCache",
        CACHE_DEFAULT_TIMEOUT=20,
    )
    if test_config:
        app.config.update(test_config)
    if not app.config.get("TESTING") and (
        not app.config.get("SECRET_KEY") or not app.config.get("JWT_SECRET_KEY")
    ):
        raise RuntimeError("Set API_SECRET_KEY and JWT_SECRET_KEY before starting the API.")

    configure_logging(app)
    db.init_app(app)
    jwt.init_app(app)
    cache.init_app(app)
    app.register_blueprint(auth_bp)
    app.register_blueprint(leaves_bp)

    @jwt.unauthorized_loader
    def missing_token(_reason):
        return jsonify(error="Authentication is required."), 401

    @jwt.invalid_token_loader
    def invalid_token(_reason):
        return jsonify(error="Authentication token is invalid."), 401

    @jwt.expired_token_loader
    def expired_token(_jwt_header, _jwt_payload):
        return jsonify(error="Authentication token has expired."), 401

    @app.errorhandler(404)
    def not_found(_error):
        return jsonify(error="Resource not found."), 404

    @app.errorhandler(500)
    def unexpected_error(error):
        app.logger.exception("Unexpected API error", extra={"event": "unexpected_error"})
        db.session.rollback()
        return jsonify(error="An unexpected server error occurred."), 500

    app.logger.info(
        "API application started",
        extra={"event": "application_started", "environment": os.getenv("APP_ENV", "development")},
    )
    return app