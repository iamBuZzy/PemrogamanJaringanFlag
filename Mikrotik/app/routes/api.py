"""JSON endpoints consumed by the MNMS single-page monitoring UI."""
from flask import Blueprint, current_app, jsonify

api_bp = Blueprint("api", __name__, url_prefix="/api")


def get_service():
    # Use the single service instance registered by the Flask application factory.
    return current_app.extensions["mikrotik_service"]


def success(data):
    # Keep response shape consistent across all UI modules.
    return jsonify({"success": True, "data": data})


@api_bp.get("/health")
def health():
    return jsonify({"success": True, "message": "Flask MNMS berjalan."})


@api_bp.get("/dashboard")
def dashboard_data():
    return success(get_service().get_dashboard())


@api_bp.get("/interfaces")
def interfaces_data():
    return success(get_service().get_interfaces())


@api_bp.get("/ip-addresses")
def ip_addresses_data():
    return success(get_service().get_ip_addresses())


@api_bp.get("/dhcp")
def dhcp_data():
    return success(get_service().get_dhcp())


@api_bp.get("/bandwidth")
def bandwidth_data():
    return success(get_service().get_bandwidth())


@api_bp.get("/firewall")
def firewall_data():
    return success(get_service().get_firewall())


@api_bp.get("/routes")
def routes_data():
    return success(get_service().get_routes())


@api_bp.get("/system")
def system_data():
    return success(get_service().get_system())


@api_bp.get("/sidebar-summary")
def sidebar_summary_data():
    # Prime shared router identity and menu counters once when the UI starts.
    return success(get_service().get_sidebar_summary())


@api_bp.get("/connection")
def connection_data():
    return success(get_service().get_connection())
