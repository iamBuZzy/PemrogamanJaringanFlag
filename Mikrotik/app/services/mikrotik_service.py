"""Mengolah data mentah RouterOS menjadi data yang siap ditampilkan."""
from app.integrations.routeros_client import RouterOSError


def _as_dict(value):
    if isinstance(value, dict):
        return value
    if isinstance(value, list) and value and isinstance(value[0], dict):
        return value[0]
    return {}


def _as_list(value):
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    if isinstance(value, dict):
        return [value]
    return []


def _to_int(value, default=0):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def _to_bool(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "yes", "1", "enabled"}


class MikroTikService:
    def __init__(self, client):
        self.client = client

    def get_dashboard(self):
        resource = _as_dict(self.client.get("system/resource"))
        identity = _as_dict(self.client.get("system/identity"))
        interfaces_raw = _as_list(self.client.get("interface"))

        total_memory = _to_int(resource.get("total-memory"))
        free_memory = _to_int(resource.get("free-memory"))
        used_memory = max(total_memory - free_memory, 0)
        memory_percent = round((used_memory / total_memory) * 100, 1) if total_memory else 0

        interfaces = []
        running_count = 0
        for item in interfaces_raw:
            running = _to_bool(item.get("running", False))
            disabled = _to_bool(item.get("disabled", False))
            if running and not disabled:
                running_count += 1
            interfaces.append({
                "name": item.get("name", "-"),
                "type": item.get("type", "-"),
                "mac_address": item.get("mac-address", "-"),
                "running": running,
                "disabled": disabled,
            })

        return {
            "router": {
                "identity": identity.get("name", "MikroTik"),
                "board": resource.get("board-name", "-"),
                "platform": resource.get("platform", "-"),
                "architecture": resource.get("architecture-name", "-"),
                "version": resource.get("version", "-"),
                "uptime": resource.get("uptime", "-"),
                "cpu": resource.get("cpu", "-"),
                "cpu_count": _to_int(resource.get("cpu-count")),
                "cpu_frequency": _to_int(resource.get("cpu-frequency")),
            },
            "usage": {
                "cpu_percent": _to_int(resource.get("cpu-load")),
                "memory_percent": memory_percent,
                "total_memory_bytes": total_memory,
                "free_memory_bytes": free_memory,
                "used_memory_bytes": used_memory,
            },
            "interfaces": {
                "total": len(interfaces),
                "running": running_count,
                "items": interfaces,
            },
        }

    def get_interfaces(self):
        raw_items = _as_list(self.client.get("interface"))
        result = []
        for item in raw_items:
            result.append({
                "name": item.get("name", "-"),
                "type": item.get("type", "-"),
                "mac_address": item.get("mac-address", "-"),
                "running": _to_bool(item.get("running", False)),
                "disabled": _to_bool(item.get("disabled", False)),
                "mtu": item.get("mtu", "-"),
            })
        return result
