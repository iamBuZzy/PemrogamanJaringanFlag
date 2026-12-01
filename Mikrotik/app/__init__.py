
"""Application factory Flask untuk MNMS."""

from flask import Flask, jsonify

from app.config import Config
from app.integrations.routeros_client import (
    RouterOSClient,
    RouterOSError
)
from app.services.mikrotik_service import MikroTikService
from app.routes.pages import pages_bp
from app.routes.api import api_bp


def create_app():
    # Membuat aplikasi Flask
    aplikasi = Flask(__name__)

    # Memuat konfigurasi
    aplikasi.config.from_object(Config)

    # Membuat koneksi ke MikroTik
    router_client = RouterOSClient(aplikasi.config)

    # Membuat service MikroTik
    aplikasi.extensions["mikrotik_service"] = (
        MikroTikService(router_client)
    )

    # Mendaftarkan Blueprint
    aplikasi.register_blueprint(pages_bp)
    aplikasi.register_blueprint(api_bp)

    # Menangani error komunikasi MikroTik
    @aplikasi.errorhandler(RouterOSError)
    def handle_router_error(error):
        aplikasi.logger.warning(
            "RouterOS request gagal: %s", error
        )

        return jsonify({
            "success": False,
            "message": str(error)
        }), error.status_code

    @aplikasi.errorhandler(404)
    def not_found(error):
        return jsonify({
            "success": False,
            "message": "Endpoint atau halaman tidak ditemukan."
        }), 404

    return aplikasi
