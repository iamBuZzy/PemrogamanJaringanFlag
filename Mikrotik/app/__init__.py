"""Application factory MNMS."""
from flask import Flask, jsonify

from app.config import Config
from app.integrations.routeros_client import RouterOSClient, RouterOSError
from app.services.mikrotik_service import MikroTikService
from app.routes.pages import pages_bp
from app.routes.api import api_bp


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)

    client = RouterOSClient(app.config)
    app.extensions["mikrotik_service"] = MikroTikService(client)

    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp)

    @app.errorhandler(RouterOSError)
    def handle_router_error(error: RouterOSError):
        app.logger.warning("RouterOS request gagal: %s", error)
        return jsonify({"success": False, "message": str(error)}), error.status_code

    @app.errorhandler(404)
    def not_found(_error):
        return jsonify({"success": False, "message": "Halaman atau endpoint tidak ditemukan."}), 404

    return app
