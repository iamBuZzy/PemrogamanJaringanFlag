"""REST API internal yang dipanggil oleh JavaScript frontend."""
from flask import Blueprint, current_app, jsonify

api_bp = Blueprint("api", __name__, url_prefix="/api")


def get_service():
    return current_app.extensions["mikrotik_service"]


@api_bp.get("/health")
def health():
    return jsonify({"success": True, "message": "Flask MNMS berjalan."})


@api_bp.get("/dashboard")
def dashboard_data():
    data = get_service().get_dashboard()
    return jsonify({"success": True, "data": data})


@api_bp.get("/interfaces")
def interfaces_data():
    data = get_service().get_interfaces()
    return jsonify({"success": True, "data": data})
