"""Mengubah data mentah RouterOS menjadi data yang siap ditampilkan UI."""


def as_dict(value):
    if isinstance(value, dict):
        return value
    if isinstance(value, list) and value and isinstance(value[0], dict):
        return value[0]
    return {}


def as_list(value):
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    if isinstance(value, dict):
        return [value]
    return []


def to_int(value, default=0):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def to_bool(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "yes", "1", "enabled"}


class MikroTikService:
    def __init__(self, client):
        self.client = client

    def get_dashboard(self):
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
                "name": row.get("name", "-"),
                "type": row.get("type", "-"),
                "mac_address": row.get("mac-address", "-"),
                "running": running,
                "disabled": disabled,
                "mtu": row.get("mtu", "-"),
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
            "interfaces": {
                "total": len(items),
                "running": running_count,
                "items": items,
            },
        }

    def get_interfaces(self):
        return as_list(self.client.get("interface"))
