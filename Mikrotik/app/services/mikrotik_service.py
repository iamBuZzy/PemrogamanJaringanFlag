"""Service layer MNMS Flask: pembacaan & Full Live CRUD MikroTik via RouterOS REST API."""
import json
import re
import threading
import time


class ValidationError(Exception):
    """Error validasi input dari frontend REST API."""

    def __init__(self, message: str):
        super().__init__(message)
        self.status_code = 400


def as_dict(value):
    if isinstance(value, dict):
        return value
    if isinstance(value, list) and value and isinstance(value[0], dict):
        return value[0]
    return {}


def as_list(value):
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    if isinstance(value, dict) and value:
        return [value]
    return []


def to_int(value, default=0):
    try:
        return int(str(value).strip().replace(",", ""))
    except (TypeError, ValueError):
        return default


def to_bool(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "yes", "1", "enabled"}


def to_ros_bool(value):
    return "true" if to_bool(value) else "false"


def field(row, key, default="—"):
    value = row.get(key, default) if isinstance(row, dict) else default
    return default if value in (None, "") else value


def clean_text(value):
    return "" if value is None else str(value).strip()


def require_id(item_id, label="ID"):
    cleaned = clean_text(item_id)
    if not cleaned:
        raise ValidationError(f"{label} wajib diisi.")
    return cleaned


def validate_ipv4(ip, label="Alamat IPv4"):
    value = clean_text(ip)
    if not re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", value):
        raise ValidationError(f"{label} tidak valid (contoh: 192.168.10.1).")
    octets = [int(part) for part in value.split(".")]
    if any(part < 0 or part > 255 for part in octets):
        raise ValidationError(f"{label} tidak valid.")
    return value


def validate_ipv4_cidr(cidr, label="Alamat IPv4 CIDR"):
    value = clean_text(cidr)
    parts = value.split("/")
    if len(parts) != 2:
        raise ValidationError(f"{label} harus menggunakan format CIDR, contoh 192.168.10.1/24.")
    validate_ipv4(parts[0], label)
    try:
        prefix = int(parts[1])
    except ValueError as exc:
        raise ValidationError("Prefix CIDR harus berada di antara 0 dan 32.") from exc
    if prefix < 0 or prefix > 32:
        raise ValidationError("Prefix CIDR harus berada di antara 0 dan 32.")
    return f"{parts[0]}/{prefix}"


def validate_mac(mac):
    value = clean_text(mac).upper()
    if not re.match(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$", value):
        raise ValidationError("Format MAC Address tidak valid (contoh: AA:BB:CC:DD:EE:FF).")
    return value


def validate_rate_limit(raw_value, label="Limit Bandwidth"):
    value = clean_text(raw_value)
    if not value or value == "0":
        return "0"
    if not re.match(r"^\d+(\.\d+)?[kKmMgG]?$", value):
        raise ValidationError(
            f"{label} tidak valid (contoh: 5M, 512k, 10M, atau 0 untuk unlimited)."
        )
    return value


def format_rate_display(raw):
    text = clean_text(raw)
    if not text or text == "0":
        return "Unlimited"
    if text.isdigit():
        bps = int(text)
        if bps >= 1_000_000_000:
            val = bps / 1_000_000_000
            return f"{int(val) if bps % 1_000_000_000 == 0 else round(val, 1)}G"
        if bps >= 1_000_000:
            val = bps / 1_000_000
            return f"{int(val) if bps % 1_000_000 == 0 else round(val, 1)}M"
        if bps >= 1_000:
            val = bps / 1_000
            return f"{int(val) if bps % 1_000 == 0 else round(val, 1)}k"
        return f"{bps} bps"
    return text


def pick_optional_string(target, ros_key, raw_value, allow_empty=False):
    if raw_value is None:
        return
    cleaned = clean_text(raw_value)
    if cleaned or allow_empty:
        target[ros_key] = cleaned


class MikroTikService:
    """Full CRUD & monitoring service layer untuk MNMS Flask."""

    def __init__(self, client):
        self.client = client
        self._menu_cache = {}
        self._cache_lock = threading.Lock()
        self._default_ttl = 30.0
        self._last_traffic_snapshot = None

    @staticmethod
    def _cache_key(endpoint, params=None):
        if params:
            return f"{endpoint}?{json.dumps(params, sort_keys=True)}"
        return endpoint

    def invalidate_cache(self, *prefixes):
        with self._cache_lock:
            if not prefixes:
                self._menu_cache.clear()
                return
            to_delete = [
                key
                for key in self._menu_cache
                if any(
                    key == prefix or key.startswith(f"{prefix}?") or key.startswith(f"{prefix}/")
                    for prefix in prefixes
                )
            ]
            for key in to_delete:
                del self._menu_cache[key]

    def get_menu(self, endpoint, params=None, *, force=False, ttl=None):
        ttl_sec = self._default_ttl if ttl is None else float(ttl)
        key = self._cache_key(endpoint, params)
        if not force:
            with self._cache_lock:
                hit = self._menu_cache.get(key)
                if hit and (time.monotonic() - hit["time"] <= ttl_sec):
                    return hit["data"]
        data = self.client.get(endpoint, params=params)
        with self._cache_lock:
            self._menu_cache[key] = {"time": time.monotonic(), "data": data}
        return data

    # =========================================================================
    # OVERVIEW, BANDWIDTH, SIDEBAR & CONNECTION
    # =========================================================================

    def get_dashboard(self, force=False):
        resource = as_dict(self.get_menu("system/resource", force=force, ttl=8))
        identity = as_dict(self.get_menu("system/identity", force=force))
        interfaces_raw = as_list(self.get_menu("interface", force=force, ttl=8))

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
                "id": row.get(".id", ""),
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

    def get_bandwidth(self):
        now_rows = as_list(self.client.get("interface"))
        now_time = time.monotonic()
        has_bytes = any("rx-byte" in r or "tx-byte" in r for r in now_rows)

        if not has_bytes:
            running = [
                str(r.get("name"))
                for r in now_rows
                if r.get("name") and to_bool(r.get("running")) and not to_bool(r.get("disabled"))
            ]
            samples = as_list(self.client.monitor_traffic(running)) if running else []
            return [
                {
                    "name": field(row, "name"),
                    "rx_bps": to_int(row.get("rx-bits-per-second")),
                    "tx_bps": to_int(row.get("tx-bits-per-second")),
                    "rx_pps": to_int(row.get("rx-packets-per-second")),
                    "tx_pps": to_int(row.get("tx-packets-per-second")),
                }
                for row in samples
            ]

        with self._cache_lock:
            self._menu_cache["interface"] = {"time": now_time, "data": now_rows}

        prev = self._last_traffic_snapshot
        if not prev or (now_time - prev["time"] > 20.0) or (now_time - prev["time"] < 0.25):
            prev = {"time": now_time, "rows": now_rows}
            time.sleep(0.6)
            now_rows = as_list(self.client.get("interface"))
            now_time = time.monotonic()
            with self._cache_lock:
                self._menu_cache["interface"] = {"time": now_time, "data": now_rows}

        self._last_traffic_snapshot = {"time": now_time, "rows": now_rows}
        dt_sec = max(now_time - prev["time"], 0.25)
        prev_by_name = {str(r.get("name")): r for r in prev["rows"]}

        result = []
        for row in now_rows:
            if not (row.get("name") and to_bool(row.get("running")) and not to_bool(row.get("disabled"))):
                continue
            old = prev_by_name.get(str(row.get("name")), row)
            rx_bytes = max(to_int(row.get("rx-byte")) - to_int(old.get("rx-byte")), 0)
            tx_bytes = max(to_int(row.get("tx-byte")) - to_int(old.get("tx-byte")), 0)
            rx_pkts = max(to_int(row.get("rx-packet")) - to_int(old.get("rx-packet")), 0)
            tx_pkts = max(to_int(row.get("tx-packet")) - to_int(old.get("tx-packet")), 0)
            result.append({
                "name": field(row, "name"),
                "rx_bps": round((rx_bytes * 8) / dt_sec),
                "tx_bps": round((tx_bytes * 8) / dt_sec),
                "rx_pps": round(rx_pkts / dt_sec),
                "tx_pps": round(tx_pkts / dt_sec),
            })
        return result

    def get_sidebar_summary(self, force=False):
        identity = as_dict(self.get_menu("system/identity", force=force, ttl=60))
        warnings = []

        def count_rows(endpoint):
            if not force:
                with self._cache_lock:
                    full_hit = self._menu_cache.get(endpoint)
                    if full_hit and (time.monotonic() - full_hit["time"] <= 60):
                        return len(as_list(full_hit["data"]))
            try:
                rows = self.get_menu(endpoint, params={".proplist": ".id"}, force=force, ttl=60)
                return len(as_list(rows))
            except Exception as exc:
                warnings.append(f"{endpoint}: {exc}")
                return None

        interface_count = count_rows("interface")
        ip_count = count_rows("ip/address")
        dhcp_lease_count = count_rows("ip/dhcp-server/lease")
        filter_count = count_rows("ip/firewall/filter")
        nat_count = count_rows("ip/firewall/nat")
        route_count = count_rows("ip/route")

        return {
            "identity": field(identity, "name", "MikroTik"),
            "connected": True,
            "counts": {
                "interfaces": interface_count,
                "ip_addresses": ip_count,
                "dhcp_leases": dhcp_lease_count,
                "firewall_rules": None if filter_count is None or nat_count is None else filter_count + nat_count,
                "routes": route_count,
            },
            "warnings": warnings,
        }

    def get_connection(self, force=False):
        identity = as_dict(self.get_menu("system/identity", force=force))
        return {
            "connected": True,
            "identity": field(identity, "name", "MikroTik"),
            "rest_url": self.client.base_url,
            "transport": "HTTPS" if self.client.base_url.startswith("https://") else "HTTP",
            "mode": "Full CRUD & Monitoring (Python Flask REST API)",
        }

    # =========================================================================
    # 1. INTERFACES (READ + UPDATE)
    # =========================================================================

    @staticmethod
    def normalize_interface(row):
        return {
            "id": row.get(".id", ""),
            "name": field(row, "name"),
            "default_name": row.get("default-name", ""),
            "type": field(row, "type"),
            "mac_address": field(row, "mac-address"),
            "mac-address": field(row, "mac-address"),
            "mtu": field(row, "mtu"),
            "actual_mtu": field(row, "actual-mtu"),
            "running": to_bool(row.get("running")),
            "disabled": to_bool(row.get("disabled")),
            "dynamic": to_bool(row.get("dynamic")),
            "comment": row.get("comment", ""),
        }

    def get_interfaces(self, force=False):
        return [self.normalize_interface(r) for r in as_list(self.get_menu("interface", force=force))]

    def update_interface(self, item_id, payload=None):
        payload = payload or {}
        target_id = require_id(item_id, "Interface ID")
        body = {}

        if "name" in payload and payload["name"] is not None:
            name = clean_text(payload["name"])
            if not name:
                raise ValidationError("Nama interface tidak boleh kosong.")
            body["name"] = name
        if "mtu" in payload and clean_text(payload["mtu"]) != "":
            mtu_str = clean_text(payload["mtu"])
            if mtu_str.lower() != "auto":
                try:
                    mtu_num = int(mtu_str)
                except ValueError as exc:
                    raise ValidationError("MTU harus berupa angka 68–65535 atau 'auto'.") from exc
                if mtu_num < 68 or mtu_num > 65535:
                    raise ValidationError("MTU harus berupa angka 68–65535 atau 'auto'.")
            body["mtu"] = mtu_str
        if "comment" in payload and payload["comment"] is not None:
            body["comment"] = clean_text(payload["comment"])
        if "disabled" in payload and payload["disabled"] is not None:
            body["disabled"] = to_ros_bool(payload["disabled"])

        if not body:
            raise ValidationError("Tidak ada field interface yang diubah.")
        updated = as_dict(self.client.patch(f"interface/{target_id}", body))
        return self.normalize_interface(updated) if updated else {"id": target_id, **body}

    # =========================================================================
    # 2. IP ADDRESSES (FULL LIVE CRUD)
    # =========================================================================

    @staticmethod
    def normalize_ip_address(row):
        iface = row.get("interface", "—")
        return {
            "id": row.get(".id", ""),
            "address": field(row, "address"),
            "network": field(row, "network"),
            "interface": iface,
            "actual_interface": row.get("actual-interface", iface),
            "dynamic": to_bool(row.get("dynamic")),
            "disabled": to_bool(row.get("disabled")),
            "invalid": to_bool(row.get("invalid")),
            "comment": row.get("comment", ""),
        }

    def get_ip_addresses(self, force=False):
        return [self.normalize_ip_address(r) for r in as_list(self.get_menu("ip/address", force=force))]

    def create_ip_address(self, payload=None):
        payload = payload or {}
        address = validate_ipv4_cidr(payload.get("address"), "IP Address")
        iface = clean_text(payload.get("interface"))
        if not iface:
            raise ValidationError("Nama interface wajib diisi.")
        body = {
            "address": address,
            "interface": iface,
            "disabled": to_ros_bool(payload.get("disabled", False)),
        }
        pick_optional_string(body, "comment", payload.get("comment"))
        if clean_text(payload.get("network")):
            body["network"] = validate_ipv4(payload.get("network"), "Network")
        created = as_dict(self.client.put("ip/address", body))
        return self.normalize_ip_address(created)

    def update_ip_address(self, item_id, payload=None):
        payload = payload or {}
        target_id = require_id(item_id, "IP Address ID")
        body = {}

        if "address" in payload and payload["address"] is not None:
            body["address"] = validate_ipv4_cidr(payload["address"], "IP Address")
        if "interface" in payload and payload["interface"] is not None:
            iface = clean_text(payload["interface"])
            if not iface:
                raise ValidationError("Nama interface wajib diisi.")
            body["interface"] = iface
        if "network" in payload and clean_text(payload["network"]) != "":
            body["network"] = validate_ipv4(payload["network"], "Network")
        if "disabled" in payload and payload["disabled"] is not None:
            body["disabled"] = to_ros_bool(payload["disabled"])
        if "comment" in payload and payload["comment"] is not None:
            body["comment"] = clean_text(payload["comment"])

        if not body:
            raise ValidationError("Tidak ada perubahan IP Address yang dikirim.")
        updated = as_dict(self.client.patch(f"ip/address/{target_id}", body))
        return self.normalize_ip_address(updated) if updated else {"id": target_id, **body}

    def delete_ip_address(self, item_id):
        target_id = require_id(item_id, "IP Address ID")
        self.client.delete(f"ip/address/{target_id}")
        return {"id": target_id, "deleted": True}

    # =========================================================================
    # 3. DHCP SERVER, NETWORKS & LEASES (FULL LIVE CRUD)
    # =========================================================================

    @staticmethod
    def normalize_dhcp_server(row):
        return {
            "id": row.get(".id", ""),
            "name": field(row, "name"),
            "interface": field(row, "interface"),
            "address_pool": field(row, "address-pool"),
            "lease_time": field(row, "lease-time"),
            "disabled": to_bool(row.get("disabled")),
            "invalid": to_bool(row.get("invalid")),
        }

    @staticmethod
    def normalize_dhcp_network(row):
        return {
            "id": row.get(".id", ""),
            "address": field(row, "address"),
            "gateway": field(row, "gateway"),
            "dns_server": field(row, "dns-server"),
            "domain": field(row, "domain", "—"),
            "comment": row.get("comment", ""),
        }

    @staticmethod
    def normalize_dhcp_lease(row):
        return {
            "id": row.get(".id", ""),
            "address": field(row, "address"),
            "mac_address": field(row, "mac-address"),
            "host_name": field(row, "host-name"),
            "server": field(row, "server"),
            "status": field(row, "status"),
            "expires_after": field(row, "expires-after"),
            "dynamic": to_bool(row.get("dynamic")),
            "disabled": to_bool(row.get("disabled")),
            "comment": row.get("comment", ""),
        }

    def get_dhcp(self, force=False):
        servers = [self.normalize_dhcp_server(r) for r in as_list(self.get_menu("ip/dhcp-server", force=force))]
        networks = [self.normalize_dhcp_network(r) for r in as_list(self.get_menu("ip/dhcp-server/network", force=force))]
        leases = [self.normalize_dhcp_lease(r) for r in as_list(self.get_menu("ip/dhcp-server/lease", force=force))]
        pool_names = sorted({s["address_pool"] for s in servers if s["address_pool"] and s["address_pool"] != "—"})
        return {
            "servers": servers,
            "networks": networks,
            "leases": leases,
            "pools": [{"name": n} for n in pool_names],
        }

    def create_dhcp_server(self, payload=None):
        payload = payload or {}
        name = clean_text(payload.get("name"))
        iface = clean_text(payload.get("interface"))
        if not name:
            raise ValidationError("Nama DHCP Server wajib diisi.")
        if not iface:
            raise ValidationError("Interface DHCP Server wajib diisi.")
        body = {"name": name, "interface": iface, "disabled": to_ros_bool(payload.get("disabled", False))}
        pick_optional_string(body, "address-pool", payload.get("address_pool"))
        pick_optional_string(body, "lease-time", payload.get("lease_time"))
        return self.normalize_dhcp_server(as_dict(self.client.put("ip/dhcp-server", body)))

    def update_dhcp_server(self, item_id, payload=None):
        payload = payload or {}
        target_id = require_id(item_id, "DHCP Server ID")
        body = {}
        if "name" in payload and payload["name"] is not None:
            name = clean_text(payload["name"])
            if not name:
                raise ValidationError("Nama DHCP Server wajib diisi.")
            body["name"] = name
        if "interface" in payload and payload["interface"] is not None:
            iface = clean_text(payload["interface"])
            if not iface:
                raise ValidationError("Interface wajib diisi.")
            body["interface"] = iface
        pick_optional_string(body, "address-pool", payload.get("address_pool"), allow_empty=True)
        pick_optional_string(body, "lease-time", payload.get("lease_time"))
        if "disabled" in payload and payload["disabled"] is not None:
            body["disabled"] = to_ros_bool(payload["disabled"])
        if not body:
            raise ValidationError("Tidak ada perubahan DHCP Server yang dikirim.")
        updated = as_dict(self.client.patch(f"ip/dhcp-server/{target_id}", body))
        return self.normalize_dhcp_server(updated) if updated else {"id": target_id, **body}

    def delete_dhcp_server(self, item_id):
        target_id = require_id(item_id, "DHCP Server ID")
        self.client.delete(f"ip/dhcp-server/{target_id}")
        return {"id": target_id, "deleted": True}

    def create_dhcp_network(self, payload=None):
        payload = payload or {}
        body = {"address": validate_ipv4_cidr(payload.get("address"), "DHCP Network")}
        if clean_text(payload.get("gateway")):
            body["gateway"] = validate_ipv4(payload.get("gateway"), "Gateway")
        pick_optional_string(body, "dns-server", payload.get("dns_server"))
        pick_optional_string(body, "domain", payload.get("domain"))
        pick_optional_string(body, "comment", payload.get("comment"))
        return self.normalize_dhcp_network(as_dict(self.client.put("ip/dhcp-server/network", body)))

    def update_dhcp_network(self, item_id, payload=None):
        payload = payload or {}
        target_id = require_id(item_id, "DHCP Network ID")
        body = {}
        if "address" in payload and payload["address"] is not None:
            body["address"] = validate_ipv4_cidr(payload["address"], "DHCP Network")
        if "gateway" in payload and payload["gateway"] is not None:
            gw = clean_text(payload["gateway"])
            body["gateway"] = validate_ipv4(gw, "Gateway") if gw else ""
        if "dns_server" in payload and payload["dns_server"] is not None:
            body["dns-server"] = clean_text(payload["dns_server"])
        if "domain" in payload and payload["domain"] is not None:
            body["domain"] = clean_text(payload["domain"])
        if "comment" in payload and payload["comment"] is not None:
            body["comment"] = clean_text(payload["comment"])
        if not body:
            raise ValidationError("Tidak ada perubahan DHCP Network yang dikirim.")
        updated = as_dict(self.client.patch(f"ip/dhcp-server/network/{target_id}", body))
        return self.normalize_dhcp_network(updated) if updated else {"id": target_id, **body}

    def delete_dhcp_network(self, item_id):
        target_id = require_id(item_id, "DHCP Network ID")
        self.client.delete(f"ip/dhcp-server/network/{target_id}")
        return {"id": target_id, "deleted": True}

    def create_dhcp_lease(self, payload=None):
        payload = payload or {}
        body = {
            "address": validate_ipv4(payload.get("address"), "IP Address Lease"),
            "mac-address": validate_mac(payload.get("mac_address")),
            "disabled": to_ros_bool(payload.get("disabled", False)),
        }
        pick_optional_string(body, "server", payload.get("server"))
        pick_optional_string(body, "comment", payload.get("comment"))
        return self.normalize_dhcp_lease(as_dict(self.client.put("ip/dhcp-server/lease", body)))

    def update_dhcp_lease(self, item_id, payload=None):
        payload = payload or {}
        target_id = require_id(item_id, "DHCP Lease ID")
        body = {}
        if "address" in payload and payload["address"] is not None:
            body["address"] = validate_ipv4(payload["address"], "IP Address Lease")
        if "mac_address" in payload and payload["mac_address"] is not None:
            body["mac-address"] = validate_mac(payload["mac_address"])
        if "server" in payload and payload["server"] is not None:
            body["server"] = clean_text(payload["server"])
        if "disabled" in payload and payload["disabled"] is not None:
            body["disabled"] = to_ros_bool(payload["disabled"])
        if "comment" in payload and payload["comment"] is not None:
            body["comment"] = clean_text(payload["comment"])
        if not body:
            raise ValidationError("Tidak ada perubahan DHCP Lease yang dikirim.")
        updated = as_dict(self.client.patch(f"ip/dhcp-server/lease/{target_id}", body))
        return self.normalize_dhcp_lease(updated) if updated else {"id": target_id, **body}

    def make_dhcp_lease_static(self, item_id):
        target_id = require_id(item_id, "DHCP Lease ID")
        self.client.post("ip/dhcp-server/lease/make-static", {".id": target_id})
        return {"id": target_id, "static": True}

    def delete_dhcp_lease(self, item_id):
        target_id = require_id(item_id, "DHCP Lease ID")
        self.client.delete(f"ip/dhcp-server/lease/{target_id}")
        return {"id": target_id, "deleted": True}

    # =========================================================================
    # 4. FIREWALL FILTER & NAT RULES (FULL LIVE CRUD)
    # =========================================================================

    @staticmethod
    def normalize_firewall_rule(row):
        return {
            "id": row.get(".id", ""),
            "chain": field(row, "chain"),
            "action": field(row, "action"),
            "protocol": field(row, "protocol", "any"),
            "raw_protocol": row.get("protocol", ""),
            "src_address": field(row, "src-address", "any"),
            "raw_src_address": row.get("src-address", ""),
            "dst_address": field(row, "dst-address", "any"),
            "raw_dst_address": row.get("dst-address", ""),
            "src_port": row.get("src-port", ""),
            "dst_port": row.get("dst-port", ""),
            "in_interface": field(row, "in-interface", "any"),
            "raw_in_interface": row.get("in-interface", ""),
            "out_interface": field(row, "out-interface", "any"),
            "raw_out_interface": row.get("out-interface", ""),
            "to_addresses": row.get("to-addresses", ""),
            "to_ports": row.get("to-ports", ""),
            "packets": to_int(row.get("packets")),
            "bytes": to_int(row.get("bytes")),
            "disabled": to_bool(row.get("disabled")),
            "invalid": to_bool(row.get("invalid")),
            "dynamic": to_bool(row.get("dynamic")),
            "comment": row.get("comment", ""),
        }

    def get_firewall(self, force=False):
        filters = [self.normalize_firewall_rule(r) for r in as_list(self.get_menu("ip/firewall/filter", force=force))]
        nats = [self.normalize_firewall_rule(r) for r in as_list(self.get_menu("ip/firewall/nat", force=force))]
        return {"filter": filters, "nat": nats}

    @staticmethod
    def _build_firewall_payload(kind, payload=None, is_update=False):
        payload = payload or {}
        body = {}
        if not is_update or "chain" in payload:
            chain = clean_text(payload.get("chain"))
            if not chain:
                raise ValidationError("Chain firewall wajib diisi.")
            body["chain"] = chain
        if not is_update or "action" in payload:
            action = clean_text(payload.get("action"))
            if not action:
                raise ValidationError("Action firewall wajib diisi.")
            body["action"] = action

        protocol = clean_text(payload.get("protocol"))
        src_port = clean_text(payload.get("src_port"))
        dst_port = clean_text(payload.get("dst_port"))
        if (src_port or dst_port) and not protocol and not is_update:
            raise ValidationError("Protocol (mis. tcp atau udp) wajib diisi jika menggunakan port.")

        optional_fields = [
            ("protocol", payload.get("protocol")),
            ("src-address", payload.get("src_address")),
            ("dst-address", payload.get("dst_address")),
            ("src-port", payload.get("src_port")),
            ("dst-port", payload.get("dst_port")),
            ("in-interface", payload.get("in_interface")),
            ("out-interface", payload.get("out_interface")),
            ("comment", payload.get("comment")),
        ]
        if kind == "nat":
            optional_fields.extend([
                ("to-addresses", payload.get("to_addresses")),
                ("to-ports", payload.get("to_ports")),
            ])

        for ros_key, raw_val in optional_fields:
            if raw_val is None:
                continue
            cleaned = clean_text(raw_val)
            if cleaned:
                body[ros_key] = cleaned
            elif is_update and ros_key == "comment":
                body[ros_key] = ""

        if "disabled" in payload and payload["disabled"] is not None:
            body["disabled"] = to_ros_bool(payload["disabled"])
        elif not is_update:
            body["disabled"] = "false"

        if not body:
            raise ValidationError("Tidak ada perubahan firewall rule yang dikirim.")
        return body

    def create_firewall_rule(self, kind, payload=None):
        if kind not in {"filter", "nat"}:
            raise ValidationError("Jenis firewall rule harus 'filter' atau 'nat'.")
        body = self._build_firewall_payload(kind, payload, is_update=False)
        return self.normalize_firewall_rule(as_dict(self.client.put(f"ip/firewall/{kind}", body)))

    def update_firewall_rule(self, kind, item_id, payload=None):
        if kind not in {"filter", "nat"}:
            raise ValidationError("Jenis firewall rule harus 'filter' atau 'nat'.")
        target_id = require_id(item_id, "Firewall Rule ID")
        body = self._build_firewall_payload(kind, payload, is_update=True)
        updated = as_dict(self.client.patch(f"ip/firewall/{kind}/{target_id}", body))
        return self.normalize_firewall_rule(updated) if updated else {"id": target_id, **body}

    def delete_firewall_rule(self, kind, item_id):
        if kind not in {"filter", "nat"}:
            raise ValidationError("Jenis firewall rule harus 'filter' atau 'nat'.")
        target_id = require_id(item_id, "Firewall Rule ID")
        self.client.delete(f"ip/firewall/{kind}/{target_id}")
        return {"id": target_id, "deleted": True}

    # =========================================================================
    # 5. ROUTING (/ip/route FULL LIVE CRUD)
    # =========================================================================

    @staticmethod
    def normalize_route(row):
        origin_flags = {
            "connect": to_bool(row.get("connect")),
            "static": to_bool(row.get("static")),
            "dhcp": to_bool(row.get("dhcp")),
            "bgp": to_bool(row.get("bgp")),
            "ospf": to_bool(row.get("ospf")),
            "rip": to_bool(row.get("rip")),
            "vpn": to_bool(row.get("vpn")),
            "modem": to_bool(row.get("modem")),
        }
        blackhole = to_bool(row.get("blackhole"))
        explicit_dynamic = to_bool(row.get("dynamic"))
        is_dynamic = explicit_dynamic or any(
            origin_flags[k] for k in ("connect", "dhcp", "bgp", "ospf", "rip", "vpn", "modem")
        )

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
        else:
            route_type = "Static"

        item_id = row.get(".id", "")
        return {
            "id": item_id,
            "dst_address": field(row, "dst-address"),
            "gateway": field(row, "gateway"),
            "immediate_gateway": field(row, "immediate-gw"),
            "routing_table": field(row, "routing-table", "main"),
            "distance": field(row, "distance", "1"),
            "active": to_bool(row.get("active")),
            "dynamic": is_dynamic,
            "editable": bool(item_id) and not is_dynamic,
            "route_type": route_type,
            **origin_flags,
            "disabled": to_bool(row.get("disabled")),
            "blackhole": blackhole,
            "unreachable": to_bool(row.get("unreachable")),
            "filtered": to_bool(row.get("filtered")),
            "pref_src": field(row, "pref-src", "—"),
            "comment": row.get("comment", ""),
        }

    def get_routes(self, force=False):
        return [self.normalize_route(r) for r in as_list(self.get_menu("ip/route", force=force))]

    def create_route(self, payload=None):
        payload = payload or {}
        dst_address = validate_ipv4_cidr(payload.get("dst_address"), "Destination Address")
        gateway = clean_text(payload.get("gateway"))
        if not gateway:
            raise ValidationError("Gateway wajib diisi (IP gateway atau nama interface).")
        body = {
            "dst-address": dst_address,
            "gateway": gateway,
            "disabled": to_ros_bool(payload.get("disabled", False)),
        }
        if clean_text(payload.get("distance")):
            try:
                dist = int(clean_text(payload.get("distance")))
            except ValueError as exc:
                raise ValidationError("Distance harus berupa angka antara 1 dan 255.") from exc
            if dist < 1 or dist > 255:
                raise ValidationError("Distance harus berupa angka antara 1 dan 255.")
            body["distance"] = str(dist)
        pick_optional_string(body, "routing-table", payload.get("routing_table"))
        pick_optional_string(body, "comment", payload.get("comment"))
        return self.normalize_route(as_dict(self.client.put("ip/route", body)))

    def update_route(self, item_id, payload=None):
        payload = payload or {}
        target_id = require_id(item_id, "Route ID")
        body = {}
        if "dst_address" in payload and payload["dst_address"] is not None:
            body["dst-address"] = validate_ipv4_cidr(payload["dst_address"], "Destination Address")
        if "gateway" in payload and payload["gateway"] is not None:
            gw = clean_text(payload["gateway"])
            if not gw:
                raise ValidationError("Gateway wajib diisi.")
            body["gateway"] = gw
        if "distance" in payload and clean_text(payload["distance"]) != "":
            try:
                dist = int(clean_text(payload["distance"]))
            except ValueError as exc:
                raise ValidationError("Distance harus berupa angka antara 1 dan 255.") from exc
            if dist < 1 or dist > 255:
                raise ValidationError("Distance harus berupa angka antara 1 dan 255.")
            body["distance"] = str(dist)
        pick_optional_string(body, "routing-table", payload.get("routing_table"))
        if "disabled" in payload and payload["disabled"] is not None:
            body["disabled"] = to_ros_bool(payload["disabled"])
        if "comment" in payload and payload["comment"] is not None:
            body["comment"] = clean_text(payload["comment"])
        if not body:
            raise ValidationError("Tidak ada perubahan route yang dikirim.")
        updated = as_dict(self.client.patch(f"ip/route/{target_id}", body))
        return self.normalize_route(updated) if updated else {"id": target_id, **body}

    def delete_route(self, item_id):
        target_id = require_id(item_id, "Route ID")
        self.client.delete(f"ip/route/{target_id}")
        return {"id": target_id, "deleted": True}

    # =========================================================================
    # 6. SYSTEM (ROUTER IDENTITY & USER MANAGEMENT CRUD)
    # =========================================================================

    @staticmethod
    def normalize_user(row):
        return {
            "id": row.get(".id", ""),
            "name": field(row, "name"),
            "group": field(row, "group"),
            "disabled": to_bool(row.get("disabled")),
            "last_logged_in": field(row, "last-logged-in", "—"),
            "comment": row.get("comment", ""),
        }

    def get_system(self, force=False):
        identity = as_dict(self.get_menu("system/identity", force=force))
        resource = as_dict(self.get_menu("system/resource", force=force, ttl=8))
        clock = as_dict(self.get_menu("system/clock", force=force, ttl=8))
        warnings = []

        def optional_rows(endpoint, params, ttl=20):
            try:
                return as_list(self.get_menu(endpoint, params=params, force=force, ttl=ttl))
            except Exception as exc:
                warnings.append(f"{endpoint}: {exc}")
                return []

        packages = optional_rows("system/package", {".proplist": "name,version,build-time,disabled"}, 60)
        users = optional_rows("user", {".proplist": ".id,name,group,disabled,last-logged-in,comment"}, 15)
        groups = optional_rows("user/group", {".proplist": "name,policy"}, 60)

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
                "name": field(r, "name"),
                "version": field(r, "version"),
                "build_time": field(r, "build-time"),
                "disabled": to_bool(r.get("disabled")),
            } for r in packages],
            "users": [self.normalize_user(r) for r in users],
            "groups": [{"name": field(r, "name"), "policy": field(r, "policy")} for r in groups],
            "warnings": warnings,
        }

    def update_identity(self, payload=None):
        payload = payload or {}
        name = clean_text(payload.get("name"))
        if not name:
            raise ValidationError("Nama Router Identity tidak boleh kosong.")
        if len(name) > 64:
            raise ValidationError("Nama Router Identity maksimal 64 karakter.")
        self.client.post("system/identity/set", {"name": name})
        return {"name": name}

    def create_user(self, payload=None):
        payload = payload or {}
        name = clean_text(payload.get("name"))
        group = clean_text(payload.get("group"))
        password = "" if payload.get("password") is None else str(payload.get("password"))
        if not name:
            raise ValidationError("Username wajib diisi.")
        if not group:
            raise ValidationError("Group user wajib dipilih.")
        if not password:
            raise ValidationError("Password wajib diisi untuk user baru.")
        body = {
            "name": name,
            "group": group,
            "password": password,
            "disabled": to_ros_bool(payload.get("disabled", False)),
        }
        pick_optional_string(body, "comment", payload.get("comment"))
        return self.normalize_user(as_dict(self.client.put("user", body)))

    def update_user(self, item_id, payload=None):
        payload = payload or {}
        target_id = require_id(item_id, "User ID")
        body = {}
        if "name" in payload and payload["name"] is not None:
            name = clean_text(payload["name"])
            if not name:
                raise ValidationError("Username wajib diisi.")
            body["name"] = name
        if "group" in payload and payload["group"] is not None:
            group = clean_text(payload["group"])
            if not group:
                raise ValidationError("Group user wajib diisi.")
            body["group"] = group
        if payload.get("password"):
            body["password"] = str(payload["password"])
        if "disabled" in payload and payload["disabled"] is not None:
            body["disabled"] = to_ros_bool(payload["disabled"])
        if "comment" in payload and payload["comment"] is not None:
            body["comment"] = clean_text(payload["comment"])
        if not body:
            raise ValidationError("Tidak ada perubahan user yang dikirim.")
        updated = as_dict(self.client.patch(f"user/{target_id}", body))
        return self.normalize_user(updated) if updated else {"id": target_id}

    def delete_user(self, item_id):
        target_id = require_id(item_id, "User ID")
        self.client.delete(f"user/{target_id}")
        return {"id": target_id, "deleted": True}

    # =========================================================================
    # 7. BANDWIDTH LIMIT PER PORT / TARGET (SIMPLE QUEUES)
    # =========================================================================

    @staticmethod
    def normalize_queue(row):
        raw_max = clean_text(row.get("max-limit") or "0/0")
        parts = raw_max.split("/")
        raw_up = parts[0] if len(parts) > 0 else "0"
        raw_down = parts[1] if len(parts) > 1 else "0"
        return {
            "id": row.get(".id", ""),
            "name": field(row, "name"),
            "target": field(row, "target"),
            "max_limit": raw_max,
            "upload_limit": format_rate_display(raw_up),
            "download_limit": format_rate_display(raw_down),
            "raw_upload_limit": "" if raw_up == "0" else format_rate_display(raw_up),
            "raw_download_limit": "" if raw_down == "0" else format_rate_display(raw_down),
            "disabled": to_bool(row.get("disabled")),
            "invalid": to_bool(row.get("invalid")),
            "dynamic": to_bool(row.get("dynamic")),
            "comment": row.get("comment", ""),
        }

    def get_queues(self, force=False):
        return [self.normalize_queue(r) for r in as_list(self.get_menu("queue/simple", force=force))]

    def create_queue(self, payload=None):
        payload = payload or {}
        name = clean_text(payload.get("name"))
        target = clean_text(payload.get("target"))
        if not name:
            raise ValidationError("Nama rule bandwidth wajib diisi.")
        if not target:
            raise ValidationError("Target (nama port/interface atau IP) wajib diisi.")
        up = validate_rate_limit(payload.get("upload_limit"), "Upload Limit")
        down = validate_rate_limit(payload.get("download_limit"), "Download Limit")
        body = {
            "name": name,
            "target": target,
            "max-limit": f"{up}/{down}",
            "disabled": to_ros_bool(payload.get("disabled", False)),
        }
        pick_optional_string(body, "comment", payload.get("comment"))
        return self.normalize_queue(as_dict(self.client.put("queue/simple", body)))

    def update_queue(self, item_id, payload=None):
        payload = payload or {}
        target_id = require_id(item_id, "Queue ID")
        body = {}
        if "name" in payload and payload["name"] is not None:
            name = clean_text(payload["name"])
            if not name:
                raise ValidationError("Nama rule bandwidth wajib diisi.")
            body["name"] = name
        if "target" in payload and payload["target"] is not None:
            target = clean_text(payload["target"])
            if not target:
                raise ValidationError("Target (nama port/interface atau IP) wajib diisi.")
            body["target"] = target
        if "upload_limit" in payload or "download_limit" in payload:
            up = validate_rate_limit(payload.get("upload_limit"), "Upload Limit")
            down = validate_rate_limit(payload.get("download_limit"), "Download Limit")
            body["max-limit"] = f"{up}/{down}"
        if "disabled" in payload and payload["disabled"] is not None:
            body["disabled"] = to_ros_bool(payload["disabled"])
        if "comment" in payload and payload["comment"] is not None:
            body["comment"] = clean_text(payload["comment"])
        if not body:
            raise ValidationError("Tidak ada perubahan bandwidth limit yang dikirim.")
        updated = as_dict(self.client.patch(f"queue/simple/{target_id}", body))
        return self.normalize_queue(updated) if updated else {"id": target_id, **body}

    def delete_queue(self, item_id):
        target_id = require_id(item_id, "Queue ID")
        self.client.delete(f"queue/simple/{target_id}")
        return {"id": target_id, "deleted": True}

    # =========================================================================
    # 8. WIRELESS (/interface/wireless & security-profiles)
    # =========================================================================

    @staticmethod
    def normalize_wireless_interface(row):
        return {
            "id": row.get(".id", ""),
            "name": field(row, "name"),
            "ssid": field(row, "ssid", "—"),
            "raw_ssid": row.get("ssid", ""),
            "mode": field(row, "mode"),
            "band": field(row, "band"),
            "frequency": field(row, "frequency", "auto"),
            "channel_width": field(row, "channel-width", "20mhz"),
            "security_profile": field(row, "security-profile", "default"),
            "mac_address": field(row, "mac-address"),
            "running": to_bool(row.get("running")),
            "disabled": to_bool(row.get("disabled")),
            "comment": row.get("comment", ""),
        }

    @staticmethod
    def normalize_security_profile(row):
        mode = field(row, "mode", "none")
        has_password = bool(row.get("wpa2-pre-shared-key") or row.get("wpa-pre-shared-key"))
        return {
            "id": row.get(".id", ""),
            "name": field(row, "name"),
            "mode": mode,
            "authentication_types": field(row, "authentication-types", "—"),
            "has_password": has_password,
            "is_default": to_bool(row.get("default")) or row.get("name") == "default",
        }

    @staticmethod
    def normalize_wireless_client(row):
        return {
            "id": row.get(".id", ""),
            "interface": field(row, "interface"),
            "mac_address": field(row, "mac-address"),
            "last_ip": field(row, "last-ip", "—"),
            "signal_strength": field(row, "signal-strength"),
            "tx_rate": field(row, "tx-rate"),
            "rx_rate": field(row, "rx-rate"),
            "uptime": field(row, "uptime"),
        }

    def get_wireless(self, force=False):
        warnings = []

        def safe_get(ep, ttl=15):
            try:
                return as_list(self.get_menu(ep, force=force, ttl=ttl))
            except Exception as exc:
                warnings.append(f"{ep}: {exc}")
                return []

        interfaces = safe_get("interface/wireless", 15)
        profiles = safe_get("interface/wireless/security-profiles", 20)
        clients = safe_get("interface/wireless/registration-table", 10)
        return {
            "interfaces": [self.normalize_wireless_interface(r) for r in interfaces],
            "security_profiles": [self.normalize_security_profile(r) for r in profiles],
            "clients": [self.normalize_wireless_client(r) for r in clients],
            "warnings": warnings,
        }

    def update_wireless_interface(self, item_id, payload=None):
        payload = payload or {}
        target_id = require_id(item_id, "Wireless Interface ID")
        body = {}
        if "ssid" in payload and payload["ssid"] is not None:
            ssid = clean_text(payload["ssid"])
            if not ssid:
                raise ValidationError("SSID Wi-Fi tidak boleh kosong.")
            if len(ssid) > 32:
                raise ValidationError("SSID maksimal 32 karakter.")
            body["ssid"] = ssid
        pick_optional_string(body, "mode", payload.get("mode"))
        pick_optional_string(body, "band", payload.get("band"))
        pick_optional_string(body, "frequency", payload.get("frequency"))
        pick_optional_string(body, "channel-width", payload.get("channel_width"))
        pick_optional_string(body, "security-profile", payload.get("security_profile"))
        if "disabled" in payload and payload["disabled"] is not None:
            body["disabled"] = to_ros_bool(payload["disabled"])
        if "comment" in payload and payload["comment"] is not None:
            body["comment"] = clean_text(payload["comment"])
        if not body:
            raise ValidationError("Tidak ada perubahan konfigurasi wireless yang dikirim.")
        updated = as_dict(self.client.patch(f"interface/wireless/{target_id}", body))
        return self.normalize_wireless_interface(updated) if updated else {"id": target_id, **body}

    @staticmethod
    def _build_security_profile_payload(payload=None, is_update=False):
        payload = payload or {}
        body = {}
        if not is_update or "name" in payload:
            name = clean_text(payload.get("name"))
            if not name:
                raise ValidationError("Nama Security Profile wajib diisi.")
            body["name"] = name
        mode = clean_text(payload.get("mode")) if "mode" in payload else None
        if mode is not None:
            if mode not in {"none", "dynamic-keys"}:
                raise ValidationError("Mode security harus 'none' atau 'dynamic-keys'.")
            body["mode"] = mode

        password = "" if payload.get("password") is None else str(payload.get("password"))
        if mode == "dynamic-keys" and not is_update and not password:
            raise ValidationError("Password Wi-Fi wajib diisi untuk mode WPA2 (dynamic-keys).")
        if password:
            if len(password) < 8 or len(password) > 63:
                raise ValidationError("Password Wi-Fi WPA2 harus 8–63 karakter.")
            body["authentication-types"] = clean_text(payload.get("authentication_types")) or "wpa2-psk"
            body["wpa2-pre-shared-key"] = password
        elif mode == "none":
            body["authentication-types"] = ""
            body["wpa2-pre-shared-key"] = ""

        if not body:
            raise ValidationError("Tidak ada perubahan Security Profile yang dikirim.")
        return body

    def create_security_profile(self, payload=None):
        body = self._build_security_profile_payload(payload, is_update=False)
        return self.normalize_security_profile(as_dict(self.client.put("interface/wireless/security-profiles", body)))

    def update_security_profile(self, item_id, payload=None):
        target_id = require_id(item_id, "Security Profile ID")
        body = self._build_security_profile_payload(payload, is_update=True)
        updated = as_dict(self.client.patch(f"interface/wireless/security-profiles/{target_id}", body))
        return self.normalize_security_profile(updated) if updated else {"id": target_id}

    def delete_security_profile(self, item_id):
        target_id = require_id(item_id, "Security Profile ID")
        self.client.delete(f"interface/wireless/security-profiles/{target_id}")
        return {"id": target_id, "deleted": True}
