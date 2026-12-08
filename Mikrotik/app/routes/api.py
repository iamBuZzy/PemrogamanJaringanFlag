"""Flask REST API Blueprint (/rest/* dan /api/*) untuk MNMS Full CRUD."""
from flask import Blueprint, current_app, jsonify, request, session


def get_service():
    return current_app.extensions["mikrotik_service"]


def is_fresh():
    return request.args.get("fresh") in {"1", "true"}


def json_body():
    return request.get_json(silent=True) or {}


def success(data, status_code=200, message=None):
    payload = {"success": True, "data": data}
    if message:
        payload["message"] = message
    return jsonify(payload), status_code


def mutated(data, status_code, message, *cache_prefixes):
    get_service().invalidate_cache(*cache_prefixes)
    return success(data, status_code=status_code, message=message)


def create_api_blueprint(name="api"):
    bp = Blueprint(name, __name__)

    @bp.before_request
    def require_authenticated_session():
        if request.method == "OPTIONS":
            return None
        if request.endpoint in {f"{name}.auth_login", f"{name}.auth_logout"}:
            return None
        if not session.get("authenticated"):
            return (
                jsonify(
                    {
                        "success": False,
                        "message": "Sesi login tidak valid atau telah berakhir. Silakan login terlebih dahulu.",
                    }
                ),
                401,
            )
        return None

    @bp.post("/auth/login")
    def auth_login():
        body = json_body()
        username = str(body.get("username", "")).strip()
        password = body.get("password", "")
        auth_result = current_app.extensions["router_client"].verify_credentials(username, password)
        session.clear()
        session["authenticated"] = True
        session["username"] = auth_result["username"]
        session.permanent = True
        return success(auth_result, message="Login berhasil.")

    @bp.post("/auth/logout")
    def auth_logout():
        session.clear()
        return success({"authenticated": False}, message="Logout berhasil.")

    @bp.get("/auth/session")
    def auth_session():
        return success({"authenticated": True, "username": session.get("username", "")})

    @bp.get("/health")
    def health():
        return jsonify({"success": True, "message": "MNMS Python Flask REST API berjalan."})

    @bp.get("/dashboard")
    def dashboard_data():
        return success(get_service().get_dashboard(force=is_fresh()))

    @bp.get("/bandwidth")
    def bandwidth_data():
        return success(get_service().get_bandwidth())

    @bp.get("/bandwidth/queues")
    def bandwidth_queues_data():
        return success(get_service().get_queues(force=is_fresh()))

    @bp.post("/bandwidth/queues")
    def bandwidth_queues_create():
        return mutated(
            get_service().create_queue(json_body()),
            201,
            "Limit bandwidth berhasil ditambahkan ke MikroTik.",
            "queue/simple",
        )

    @bp.patch("/bandwidth/queues/<path:item_id>")
    def bandwidth_queues_update(item_id):
        return mutated(
            get_service().update_queue(item_id, json_body()),
            200,
            "Limit bandwidth berhasil diperbarui.",
            "queue/simple",
        )

    @bp.delete("/bandwidth/queues/<path:item_id>")
    def bandwidth_queues_delete(item_id):
        return mutated(
            get_service().delete_queue(item_id),
            200,
            "Limit bandwidth berhasil dihapus dari MikroTik.",
            "queue/simple",
        )

    @bp.get("/sidebar-summary")
    def sidebar_summary_data():
        return success(get_service().get_sidebar_summary(force=is_fresh()))

    @bp.get("/connection")
    def connection_data():
        return success(get_service().get_connection(force=is_fresh()))

    # 1. Interfaces
    @bp.get("/interfaces")
    def interfaces_data():
        return success(get_service().get_interfaces(force=is_fresh()))

    @bp.patch("/interfaces/<path:item_id>")
    def interfaces_update(item_id):
        return mutated(
            get_service().update_interface(item_id, json_body()),
            200,
            "Konfigurasi interface berhasil diperbarui.",
            "interface",
        )

    # 2. IP Addresses
    @bp.get("/ip-addresses")
    def ip_addresses_data():
        return success(get_service().get_ip_addresses(force=is_fresh()))

    @bp.post("/ip-addresses")
    def ip_addresses_create():
        return mutated(
            get_service().create_ip_address(json_body()),
            201,
            "IP Address berhasil ditambahkan ke MikroTik.",
            "ip/address",
            "ip/route",
        )

    @bp.patch("/ip-addresses/<path:item_id>")
    def ip_addresses_update(item_id):
        return mutated(
            get_service().update_ip_address(item_id, json_body()),
            200,
            "IP Address berhasil diperbarui.",
            "ip/address",
            "ip/route",
        )

    @bp.delete("/ip-addresses/<path:item_id>")
    def ip_addresses_delete(item_id):
        return mutated(
            get_service().delete_ip_address(item_id),
            200,
            "IP Address berhasil dihapus dari MikroTik.",
            "ip/address",
            "ip/route",
        )

    # 3. DHCP
    @bp.get("/dhcp")
    def dhcp_data():
        return success(get_service().get_dhcp(force=is_fresh()))

    @bp.post("/dhcp/servers")
    def dhcp_servers_create():
        return mutated(get_service().create_dhcp_server(json_body()), 201, "DHCP Server berhasil ditambahkan.", "ip/dhcp-server")

    @bp.patch("/dhcp/servers/<path:item_id>")
    def dhcp_servers_update(item_id):
        return mutated(get_service().update_dhcp_server(item_id, json_body()), 200, "DHCP Server berhasil diperbarui.", "ip/dhcp-server")

    @bp.delete("/dhcp/servers/<path:item_id>")
    def dhcp_servers_delete(item_id):
        return mutated(get_service().delete_dhcp_server(item_id), 200, "DHCP Server berhasil dihapus.", "ip/dhcp-server")

    @bp.post("/dhcp/networks")
    def dhcp_networks_create():
        return mutated(get_service().create_dhcp_network(json_body()), 201, "DHCP Network berhasil ditambahkan.", "ip/dhcp-server/network")

    @bp.patch("/dhcp/networks/<path:item_id>")
    def dhcp_networks_update(item_id):
        return mutated(get_service().update_dhcp_network(item_id, json_body()), 200, "DHCP Network berhasil diperbarui.", "ip/dhcp-server/network")

    @bp.delete("/dhcp/networks/<path:item_id>")
    def dhcp_networks_delete(item_id):
        return mutated(get_service().delete_dhcp_network(item_id), 200, "DHCP Network berhasil dihapus.", "ip/dhcp-server/network")

    @bp.post("/dhcp/leases")
    def dhcp_leases_create():
        return mutated(get_service().create_dhcp_lease(json_body()), 201, "Static DHCP Lease berhasil ditambahkan.", "ip/dhcp-server/lease")

    @bp.patch("/dhcp/leases/<path:item_id>")
    def dhcp_leases_update(item_id):
        return mutated(get_service().update_dhcp_lease(item_id, json_body()), 200, "DHCP Lease berhasil diperbarui.", "ip/dhcp-server/lease")

    @bp.post("/dhcp/leases/<path:item_id>/make-static")
    def dhcp_leases_make_static(item_id):
        return mutated(get_service().make_dhcp_lease_static(item_id), 200, "DHCP Lease berhasil diubah menjadi static.", "ip/dhcp-server/lease")

    @bp.delete("/dhcp/leases/<path:item_id>")
    def dhcp_leases_delete(item_id):
        return mutated(get_service().delete_dhcp_lease(item_id), 200, "DHCP Lease berhasil dihapus.", "ip/dhcp-server/lease")

    # 4. Firewall
    @bp.get("/firewall")
    def firewall_data():
        return success(get_service().get_firewall(force=is_fresh()))

    @bp.post("/firewall/<kind>")
    def firewall_create(kind):
        return mutated(
            get_service().create_firewall_rule(kind, json_body()),
            201,
            f"Firewall {kind.upper()} rule berhasil ditambahkan.",
            f"ip/firewall/{kind}",
        )

    @bp.patch("/firewall/<kind>/<path:item_id>")
    def firewall_update(kind, item_id):
        return mutated(
            get_service().update_firewall_rule(kind, item_id, json_body()),
            200,
            f"Firewall {kind.upper()} rule berhasil diperbarui.",
            f"ip/firewall/{kind}",
        )

    @bp.delete("/firewall/<kind>/<path:item_id>")
    def firewall_delete(kind, item_id):
        return mutated(
            get_service().delete_firewall_rule(kind, item_id),
            200,
            f"Firewall {kind.upper()} rule berhasil dihapus.",
            f"ip/firewall/{kind}",
        )

    # 5. Routing
    @bp.get("/routes")
    def routes_data():
        return success(get_service().get_routes(force=is_fresh()))

    @bp.post("/routes")
    def routes_create():
        return mutated(get_service().create_route(json_body()), 201, "Static route berhasil ditambahkan.", "ip/route")

    @bp.patch("/routes/<path:item_id>")
    def routes_update(item_id):
        return mutated(get_service().update_route(item_id, json_body()), 200, "Static route berhasil diperbarui.", "ip/route")

    @bp.delete("/routes/<path:item_id>")
    def routes_delete(item_id):
        return mutated(get_service().delete_route(item_id), 200, "Static route berhasil dihapus.", "ip/route")

    # 6. System
    @bp.get("/system")
    def system_data():
        return success(get_service().get_system(force=is_fresh()))

    @bp.patch("/system/identity")
    def system_identity_update():
        return mutated(get_service().update_identity(json_body()), 200, "Router Identity berhasil diperbarui.", "system/identity")

    @bp.post("/system/users")
    def system_users_create():
        return mutated(get_service().create_user(json_body()), 201, "User RouterOS berhasil ditambahkan.", "user")

    @bp.patch("/system/users/<path:item_id>")
    def system_users_update(item_id):
        return mutated(get_service().update_user(item_id, json_body()), 200, "User RouterOS berhasil diperbarui.", "user")

    @bp.delete("/system/users/<path:item_id>")
    def system_users_delete(item_id):
        return mutated(get_service().delete_user(item_id), 200, "User RouterOS berhasil dihapus.", "user")

    # 8. Wireless
    @bp.get("/wireless")
    def wireless_data():
        return success(get_service().get_wireless(force=is_fresh()))

    @bp.patch("/wireless/interfaces/<path:item_id>")
    def wireless_interface_update(item_id):
        return mutated(
            get_service().update_wireless_interface(item_id, json_body()),
            200,
            "Konfigurasi Wi-Fi berhasil diperbarui.",
            "interface/wireless",
            "interface",
        )

    @bp.post("/wireless/security-profiles")
    def wireless_profile_create():
        return mutated(
            get_service().create_security_profile(json_body()),
            201,
            "Security Profile Wi-Fi berhasil ditambahkan.",
            "interface/wireless/security-profiles",
        )

    @bp.patch("/wireless/security-profiles/<path:item_id>")
    def wireless_profile_update(item_id):
        return mutated(
            get_service().update_security_profile(item_id, json_body()),
            200,
            "Security Profile Wi-Fi berhasil diperbarui.",
            "interface/wireless/security-profiles",
        )

    @bp.delete("/wireless/security-profiles/<path:item_id>")
    def wireless_profile_delete(item_id):
        return mutated(
            get_service().delete_security_profile(item_id),
            200,
            "Security Profile Wi-Fi berhasil dihapus.",
            "interface/wireless/security-profiles",
        )

    return bp
