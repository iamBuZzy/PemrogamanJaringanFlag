"""HTML page routes untuk MNMS Flask."""
from flask import Blueprint, current_app, make_response, render_template

pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/")
def dashboard_page():
    router_ip = current_app.config.get("MIKROTIK_HOST", "—")
    response = make_response(render_template("dashboard.html", router_ip=router_ip))
    response.headers["Cache-Control"] = "no-store"
    return response
