import os

from cachelib import FileSystemCache
from flask import Flask, jsonify
from flask_wtf.csrf import CSRFError

from .extensions import csrf, server_session
from .logging_config import configure_logging
from .routes import client_bp


def create_app(test_config=None):
    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder="../templates",
        static_folder="../static",
    )
    os.makedirs(app.instance_path, exist_ok=True)
    session_dir = os.path.join(app.instance_path, "sessions")
    os.makedirs(session_dir, exist_ok=True)
    app.config.from_mapping(
        SECRET_KEY=os.getenv("CLIENT_SECRET_KEY"),
        API_BASE_URL=os.getenv("API_BASE_URL", "http://127.0.0.1:5001"),
        API_TIMEOUT=5,
        SESSION_TYPE="cachelib",
        SESSION_CACHELIB=FileSystemCache(session_dir, threshold=500),
        SESSION_PERMANENT=False,
        SESSION_ID_LENGTH=32,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "false").lower() == "true",
        WTF_CSRF_TIME_LIMIT=None,
    )
    if test_config:
        app.config.update(test_config)
    if not app.config.get("TESTING") and not app.config.get("SECRET_KEY"):
        raise RuntimeError("Set CLIENT_SECRET_KEY before starting the client.")

    configure_logging(app)
    server_session.init_app(app)
    csrf.init_app(app)
    app.register_blueprint(client_bp)

    @app.errorhandler(CSRFError)
    def csrf_error(error):
        if request_path_is_ajax():
            return jsonify(error="Your session check expired. Refresh the page and try again."), 400
        return "The form session expired. Refresh the page and try again.", 400

    app.logger.info(
        "Client application started",
        extra={"event": "application_started", "environment": os.getenv("APP_ENV", "development")},
    )
    return app


def request_path_is_ajax():
    from flask import request

    return request.path.startswith("/client-api/")