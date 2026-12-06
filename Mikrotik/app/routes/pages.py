"""HTML page routes for MNMS."""
from flask import Blueprint, current_app, render_template

pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/")
def dashboard_page():
    # Pass configured router IP to the UI instead of hardcoding it in JavaScript.
    router_ip = current_app.config.get("MIKROTIK_HOST", "—")
    return render_template("dashboard.html", router_ip=router_ip)
