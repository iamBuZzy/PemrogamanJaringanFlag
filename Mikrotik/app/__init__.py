"""Application factory MNMS Python Flask."""
from flask import Flask, jsonify, request

from app.config import Config
from app.integrations.routeros_client import RouterOSClient, RouterOSError
from app.routes.api import create_api_blueprint
from app.routes.pages import pages_bp
from app.services.mikrotik_service import MikroTikService, ValidationError


def create_app(config_override=None, client=None) -> Flask:
    app = Flask(
        __name__,
        template_folder="../views",
        static_folder="../public",
        static_url_path="/static",
    )
    app.config.from_object(Config)
    if config_override:
        app.config.update(config_override)
    if app.config.get("TESTING") and "SESSION_COOKIE_SECURE" not in (config_override or {}):
        app.config["SESSION_COOKIE_SECURE"] = False

    router_client = client or RouterOSClient(app.config)
    app.extensions["router_client"] = router_client
    app.extensions["mikrotik_service"] = MikroTikService(router_client)

    app.register_blueprint(pages_bp)
    app.register_blueprint(create_api_blueprint("rest_api"), url_prefix="/rest")
    app.register_blueprint(create_api_blueprint("legacy_api"), url_prefix="/api")

    @app.before_request
    def handle_cors_preflight():
        if request.method == "OPTIONS" and request.path.startswith(("/rest/", "/api/")):
            return ("", 204)
        return None

    @app.after_request
    def add_security_and_cors_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.path.startswith(("/rest/", "/api/")):
            response.headers["Access-Control-Allow-Origin"] = "*"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, PUT, DELETE, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Accept"
        return response

    @app.errorhandler(ValidationError)
    def handle_validation_error(error: ValidationError):
        return jsonify({"success": False, "message": str(error)}), error.status_code

    @app.errorhandler(RouterOSError)
    def handle_router_error(error: RouterOSError):
        app.logger.warning("RouterOS request gagal: %s", error)
        return jsonify({"success": False, "message": str(error)}), error.status_code

    @app.errorhandler(404)
    def not_found(_error):
        return jsonify({"success": False, "message": "Halaman atau endpoint tidak ditemukan."}), 404

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        app.logger.exception("Unhandled Flask error: %s", error)
        return jsonify({"success": False, "message": "Terjadi kesalahan internal pada backend Flask."}), 500

    return app
