"""Route untuk halaman HTML."""
from flask import Blueprint, render_template

pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/")
def dashboard_page():
    return render_template("dashboard.html")
