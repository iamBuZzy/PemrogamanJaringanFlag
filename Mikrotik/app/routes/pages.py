"""HTML page routes dan autentikasi session untuk MNMS Flask."""
from flask import Blueprint, current_app, jsonify, make_response, redirect, render_template, request, session, url_for

from app.integrations.routeros_client import RouterOSError

pages_bp = Blueprint("pages", __name__)


def _no_store(template_name: str, status_code: int = 200, **context):
    response = make_response(render_template(template_name, **context), status_code)
    response.headers["Cache-Control"] = "no-store"
    return response


@pages_bp.get("/")
def dashboard_page():
    if not session.get("authenticated"):
        return redirect(url_for("pages.login_page"))
    router_ip = current_app.config.get("MIKROTIK_HOST", "—")
    current_user = session.get("username", "admin")
    return _no_store("dashboard.html", router_ip=router_ip, current_user=current_user)


@pages_bp.route("/login", methods=["GET", "POST"])
def login_page():
    if session.get("authenticated"):
        if request.is_json:
            return jsonify({"success": True, "data": {"username": session.get("username", "")}})
        return redirect(url_for("pages.dashboard_page"))

    router_ip = current_app.config.get("MIKROTIK_HOST", "—")
    if request.method == "GET":
        return _no_store("login.html", router_ip=router_ip, username="", error="")

    payload = request.get_json(silent=True) if request.is_json else request.form
    username = str((payload or {}).get("username", "")).strip()
    password = (payload or {}).get("password", "")

    try:
        auth_result = current_app.extensions["router_client"].verify_credentials(username, password)
    except RouterOSError as exc:
        if request.is_json:
            return jsonify({"success": False, "message": str(exc)}), exc.status_code
        return _no_store(
            "login.html",
            status_code=exc.status_code,
            router_ip=router_ip,
            username=username,
            error=str(exc),
        )

    session.clear()
    session["authenticated"] = True
    session["username"] = auth_result["username"]
    session.permanent = True

    if request.is_json:
        return jsonify({"success": True, "data": auth_result, "message": "Login berhasil."})
    return redirect(url_for("pages.dashboard_page"))


@pages_bp.post("/logout")
def logout_page():
    session.clear()
    return redirect(url_for("pages.login_page"))
