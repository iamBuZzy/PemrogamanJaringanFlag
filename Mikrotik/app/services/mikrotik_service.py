"""Transform raw RouterOS REST responses into read-only UI data."""


def as_dict(value):
    # Normalize one record returned as an object or a one-row list.
    if isinstance(value, dict):
        return value
    if isinstance(value, list) and value and isinstance(value[0], dict):
        return value[0]
    return {}


def as_list(value):
    # Keep only dictionary records from RouterOS responses.
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    if isinstance(value, dict):
        return [value]
    return []


def to_int(value, default=0):
    # RouterOS REST commonly serializes numeric values as strings.
    try:
        return int(str(value).strip().replace(",", ""))
    except (TypeError, ValueError):
        return default


def to_bool(value):
    # Normalize RouterOS string booleans and native Python booleans.
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "yes", "1", "enabled"}


def field(row, key, default="—"):
    # Return a safe display value without exposing unrequested fields.
    value = row.get(key, default)
    return default if value in (None, "") else value


class MikroTikService:
    """Read-only service layer for the MNMS monitoring modules."""

    def __init__(self, client):
        self.client = client

    def get_dashboard(self):
        # Read the three small resources needed by the overview cards.
        resource = as_dict(self.client.get("system/resource"))
        identity = as_dict(self.client.get("system/identity"))
        interfaces_raw = as_list(self.client.get("interface"))

        total_memory = to_int(resource.get("total-memory"))
        free_memory = to_int(resource.get("free-memory"))
        used_memory = max(total_memory - free_memory, 0)
        memory_percent = round(used_memory / total_memory * 100, 1) if total_memory else 0

        items = []
        running_count = 0
        for row in interfaces_raw:
            running = to_bool(row.get("running", False))
            disabled = to_bool(row.get("disabled", False))
            if running and not disabled:
                running_count += 1
            items.append({
                "name": field(row, "name"),
                "type": field(row, "type"),
                "mac_address": field(row, "mac-address"),
                "running": running,
                "disabled": disabled,
                "mtu": field(row, "mtu"),
            })

        return {
            "router": {
                "identity": field(identity, "name", "MikroTik"),
                "board": field(resource, "board-name"),
                "platform": field(resource, "platform"),
                "architecture": field(resource, "architecture-name"),
                "version": field(resource, "version"),
                "uptime": field(resource, "uptime"),
                "cpu": field(resource, "cpu"),
                "cpu_count": to_int(resource.get("cpu-count")),
                "cpu_frequency": to_int(resource.get("cpu-frequency")),
            },
            "usage": {
                "cpu_percent": to_int(resource.get("cpu-load")),
                "memory_percent": memory_percent,
                "total_memory_bytes": total_memory,
                "free_memory_bytes": free_memory,
                "used_memory_bytes": used_memory,
            },
            "interfaces": {"total": len(items), "running": running_count, "items": items},
        }

    def get_interfaces(self):
        # Include all ports, even disabled and inactive ones, for full visibility.
        return as_list(self.client.get("interface"))

    def get_ip_addresses(self):
        # Read all configured IPv4/IPv6 address records exposed by RouterOS.
        rows = as_list(self.client.get("ip/address"))
        items = []
        for row in rows:
            interface = row.get("interface", "—")
            items.append({
                "id": row.get(".id", ""),
                "address": field(row, "address"),
                "network": field(row, "network"),
                "interface": interface,
                "actual_interface": row.get("actual-interface", interface),
                "dynamic": to_bool(row.get("dynamic", False)),
                "disabled": to_bool(row.get("disabled", False)),
                "invalid": to_bool(row.get("invalid", False)),
                "comment": row.get("comment", ""),
            })
        return items

    def get_dhcp(self):
        # Read DHCP server instances, network options, and current leases.
        servers = as_list(self.client.get("ip/dhcp-server"))
        networks = as_list(self.client.get("ip/dhcp-server/network"))
        leases = as_list(self.client.get("ip/dhcp-server/lease"))
        return {
            "servers": [{
                "name": field(row, "name"),
                "interface": field(row, "interface"),
                "address_pool": field(row, "address-pool"),
                "lease_time": field(row, "lease-time"),
                "disabled": to_bool(row.get("disabled", False)),
                "invalid": to_bool(row.get("invalid", False)),
            } for row in servers],
            "networks": [{
                "address": field(row, "address"),
                "gateway": field(row, "gateway"),
                "dns_server": field(row, "dns-server"),
                "domain": field(row, "domain", "—"),
            } for row in networks],
            "leases": [{
                "address": field(row, "address"),
                "mac_address": field(row, "mac-address"),
                "host_name": field(row, "host-name"),
                "server": field(row, "server"),
                "status": field(row, "status"),
                "expires_after": field(row, "expires-after"),
                "dynamic": to_bool(row.get("dynamic", False)),
                "disabled": to_bool(row.get("disabled", False)),
            } for row in leases],
        }

    def get_bandwidth(self):
        # Sample live bit rates with RouterOS monitor-traffic once command.
        interfaces = as_list(self.client.get("interface"))
        running = [
            str(row.get("name")) for row in interfaces
            if row.get("name") and to_bool(row.get("running", False)) and not to_bool(row.get("disabled", False))
        ]
        samples = as_list(self.client.monitor_traffic(running)) if running else []
        return [{
            "name": field(row, "name"),
            "rx_bps": to_int(row.get("rx-bits-per-second")),
            "tx_bps": to_int(row.get("tx-bits-per-second")),
            "rx_pps": to_int(row.get("rx-packets-per-second")),
            "tx_pps": to_int(row.get("tx-packets-per-second")),
        } for row in samples]

    def get_firewall(self):
        # Firewall rules are read as records only; this service exposes no setters.
        filters = as_list(self.client.get("ip/firewall/filter"))
        nat_rules = as_list(self.client.get("ip/firewall/nat"))

        def normalize(row):
            return {
                "chain": field(row, "chain"),
                "action": field(row, "action"),
                "protocol": field(row, "protocol", "any"),
                "src_address": field(row, "src-address", "any"),
                "dst_address": field(row, "dst-address", "any"),
                "in_interface": field(row, "in-interface", "any"),
                "out_interface": field(row, "out-interface", "any"),
                "packets": to_int(row.get("packets")),
                "bytes": to_int(row.get("bytes")),
                "disabled": to_bool(row.get("disabled", False)),
                "invalid": to_bool(row.get("invalid", False)),
                "comment": row.get("comment", ""),
            }
        return {"filter": [normalize(row) for row in filters], "nat": [normalize(row) for row in nat_rules]}

    def get_routes(self):
        # Read every route and its origin flags from the RouterOS v7 RIB.
        rows = as_list(self.client.get("routing/route"))
        items = []
        for row in rows:
            # RouterOS exposes route origins as separate read-only flags.
            # Connected routes are dynamic in the CLI sense, but are not static.
            origin_flags = {
                "connect": to_bool(row.get("connect", False)),
                "static": to_bool(row.get("static", False)),
                "dhcp": to_bool(row.get("dhcp", False)),
                "bgp": to_bool(row.get("bgp", False)),
                "ospf": to_bool(row.get("ospf", False)),
                "rip": to_bool(row.get("rip", False)),
                "vpn": to_bool(row.get("vpn", False)),
                "modem": to_bool(row.get("modem", False)),
            }
            blackhole = to_bool(row.get("blackhole", False))
            belongs_to = field(row, "belongs-to", "—")
            explicit_dynamic = to_bool(row.get("dynamic", False))
            is_dynamic = explicit_dynamic or any(
                origin_flags[name] for name in ("connect", "dhcp", "bgp", "ospf", "rip", "vpn", "modem")
            )

            # Prefer a specific RouterOS route origin instead of treating every
            # route without a dynamic flag as static.
            if blackhole:
                route_type = "Blackhole"
            elif origin_flags["static"]:
                route_type = "Static"
            elif origin_flags["connect"]:
                route_type = "Connected"
            elif origin_flags["dhcp"]:
                route_type = "DHCP"
            elif origin_flags["bgp"]:
                route_type = "BGP"
            elif origin_flags["ospf"]:
                route_type = "OSPF"
            elif origin_flags["rip"]:
                route_type = "RIP"
            elif origin_flags["vpn"]:
                route_type = "VPN"
            elif origin_flags["modem"]:
                route_type = "Modem"
            elif explicit_dynamic:
                route_type = "Dynamic"
            elif str(belongs_to).strip().lower() == "interface":
                # RouterOS may include interface entries in /routing/route.
                # These are neither static nor a learned routing protocol.
                route_type = "Interface"
            else:
                route_type = "Other"

            items.append({
                "dst_address": field(row, "dst-address"),
                "gateway": field(row, "gateway"),
                "immediate_gateway": field(row, "immediate-gw"),
                "routing_table": field(row, "routing-table", "main"),
                "distance": field(row, "distance"),
                "active": to_bool(row.get("active", False)),
                "dynamic": is_dynamic,
                "route_type": route_type,
                "belongs_to": belongs_to,
                **origin_flags,
                "disabled": to_bool(row.get("disabled", False)),
                "blackhole": blackhole,
                "unreachable": to_bool(row.get("unreachable", False)),
                "filtered": to_bool(row.get("filtered", False)),
                "pref_src": field(row, "pref-src", "—"),
            })
        return items

    def get_system(self):
        # Read safe fields only; user passwords and secrets are never requested.
        identity = as_dict(self.client.get("system/identity"))
        resource = as_dict(self.client.get("system/resource"))
        clock = as_dict(self.client.get("system/clock"))
        warnings = []

        def optional_rows(endpoint, params=None):
            # Some RouterOS user groups may restrict optional menus; keep other system data visible.
            try:
                return as_list(self.client.get(endpoint, params=params))
            except Exception as exc:  # Preserve a useful warning instead of failing the whole System page.
                warnings.append(f"{endpoint}: {exc}")
                return []

        packages = optional_rows("system/package", {".proplist": "name,version,build-time,disabled"})
        users = optional_rows("user", {".proplist": "name,group,disabled,last-logged-in"})
        groups = optional_rows("user/group", {".proplist": "name,policy"})
        return {
            "identity": {"name": field(identity, "name", "MikroTik")},
            "resource": {
                "version": field(resource, "version"),
                "board": field(resource, "board-name"),
                "platform": field(resource, "platform"),
                "architecture": field(resource, "architecture-name"),
                "cpu": field(resource, "cpu"),
                "cpu_count": to_int(resource.get("cpu-count")),
                "cpu_frequency": to_int(resource.get("cpu-frequency")),
                "uptime": field(resource, "uptime"),
                "total_memory": to_int(resource.get("total-memory")),
                "free_memory": to_int(resource.get("free-memory")),
            },
            "clock": {
                "date": field(clock, "date"),
                "time": field(clock, "time"),
                "time_zone": field(clock, "time-zone-name"),
                "gmt_offset": field(clock, "gmt-offset"),
            },
            "packages": [{
                "name": field(row, "name"),
                "version": field(row, "version"),
                "build_time": field(row, "build-time"),
                "disabled": to_bool(row.get("disabled", False)),
            } for row in packages],
            "users": [{
                "name": field(row, "name"),
                "group": field(row, "group"),
                "disabled": to_bool(row.get("disabled", False)),
                "last_logged_in": field(row, "last-logged-in", "—"),
            } for row in users],
            "groups": [{
                "name": field(row, "name"),
                "policy": field(row, "policy"),
            } for row in groups],
            "warnings": warnings,
        }

    def get_sidebar_summary(self):
        """Read lightweight counts and router identity for the shared sidebar."""
        identity = as_dict(self.client.get(
            "system/identity", params={".proplist": "name"}
        ))
        warnings = []

        def count_rows(endpoint, proplist):
            # Keep sidebar startup resilient if one optional menu is not readable.
            try:
                rows = self.client.get(endpoint, params={".proplist": proplist})
                return len(as_list(rows))
            except Exception as exc:
                warnings.append(f"{endpoint}: {exc}")
                return None

        interface_count = count_rows("interface", ".id,name")
        ip_count = count_rows("ip/address", ".id,address")
        dhcp_lease_count = count_rows("ip/dhcp-server/lease", ".id,address")
        filter_count = count_rows("ip/firewall/filter", ".id")
        nat_count = count_rows("ip/firewall/nat", ".id")
        route_count = count_rows("routing/route", ".id,dst-address")

        counts = {
            "interfaces": interface_count,
            "ip_addresses": ip_count,
            "dhcp_leases": dhcp_lease_count,
            "firewall_rules": None if filter_count is None or nat_count is None else filter_count + nat_count,
            "routes": route_count,
        }

        return {
            "identity": field(identity, "name", "MikroTik"),
            "connected": True,
            "counts": counts,
            "warnings": warnings,
        }

    def get_connection(self):
        # A real RouterOS read verifies the connection; this is not just Flask health.
        identity = as_dict(self.client.get("system/identity"))
        return {
            "connected": True,
            "identity": field(identity, "name", "MikroTik"),
            "rest_url": self.client.base_url,
            "transport": "HTTPS" if self.client.base_url.startswith("https://") else "HTTP",
            "mode": "Read-only monitoring",
        }
