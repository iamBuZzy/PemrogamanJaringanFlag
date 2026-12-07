"""Automated integration tests for MNMS Python Flask REST API (all 8 modules)."""
import os
import unittest

from app import create_app
from app.integrations.routeros_client import RouterOSError


class FakeRouterOSClient:
    def __init__(self):
        self.base_url = "https://192.168.22.1:443/rest"
        self.identity = {"name": "MikroTik-Lab"}
        self.interfaces = [
            {
                ".id": "*1",
                "name": "ether1",
                "type": "ether",
                "mac-address": "AA:BB:CC:00:00:01",
                "mtu": "1500",
                "running": "true",
                "disabled": "false",
                "comment": "WAN",
            }
        ]
        self.ip_addresses = [
            {
                ".id": "*10",
                "address": "192.168.22.1/24",
                "network": "192.168.22.0",
                "interface": "ether2",
                "dynamic": "false",
                "disabled": "false",
                "comment": "LAN",
            }
        ]
        self.dhcp_servers = [
            {".id": "*20", "name": "dhcp1", "interface": "ether2", "address-pool": "pool1", "lease-time": "10m", "disabled": "false"}
        ]
        self.dhcp_networks = [
            {".id": "*21", "address": "192.168.22.0/24", "gateway": "192.168.22.1", "dns-server": "8.8.8.8", "domain": "lan.local"}
        ]
        self.dhcp_leases = [
            {".id": "*22", "address": "192.168.22.10", "mac-address": "11:22:33:44:55:66", "host-name": "pc1", "server": "dhcp1", "status": "bound", "expires-after": "8m", "dynamic": "true", "disabled": "false"}
        ]
        self.firewall_filter = []
        self.firewall_nat = []
        self.routes = [
            {".id": "*40", "dst-address": "0.0.0.0/0", "gateway": "192.168.1.1", "routing-table": "main", "distance": "1", "active": "true", "static": "true", "dynamic": "false", "disabled": "false"}
        ]
        self.users = [
            {".id": "*50", "name": "admin", "group": "full", "disabled": "false", "last-logged-in": "2026-12-07"}
        ]
        self.queues = []
        self.wireless_interfaces = [
            {
                ".id": "*W1",
                "name": "wlan1",
                "ssid": "MikroTik-WiFi",
                "mode": "ap-bridge",
                "band": "2ghz-b/g/n",
                "frequency": "2412",
                "channel-width": "20mhz",
                "security-profile": "default",
                "mac-address": "AA:BB:CC:11:22:33",
                "running": "true",
                "disabled": "false",
            }
        ]
        self.wireless_profiles = [{".id": "*0", "name": "default", "mode": "none", "default": "true"}]
        self.wireless_clients = []
        self._seq = 100

    def _collections(self):
        return {
            "interface": self.interfaces,
            "ip/address": self.ip_addresses,
            "ip/dhcp-server": self.dhcp_servers,
            "ip/dhcp-server/network": self.dhcp_networks,
            "ip/dhcp-server/lease": self.dhcp_leases,
            "ip/firewall/filter": self.firewall_filter,
            "ip/firewall/nat": self.firewall_nat,
            "ip/route": self.routes,
            "user": self.users,
            "queue/simple": self.queues,
            "interface/wireless": self.wireless_interfaces,
            "interface/wireless/security-profiles": self.wireless_profiles,
        }

    def get(self, endpoint, params=None):
        mapping = {
            "system/identity": self.identity,
            "system/resource": {"board-name": "hAP lite", "platform": "MikroTik", "architecture-name": "smips", "version": "7.23.3", "uptime": "1h", "cpu": "MIPS", "cpu-count": "1", "cpu-frequency": "650", "cpu-load": "10", "total-memory": "33554432", "free-memory": "16777216"},
            "system/clock": {"date": "2026-12-07", "time": "23:00:00", "time-zone-name": "Asia/Jakarta", "gmt-offset": "+07:00"},
            "system/package": [{"name": "wireless", "version": "7.23.3", "build-time": "2026-07-30", "disabled": "false"}],
            "user/group": [{"name": "full", "policy": "read,write,policy,rest-api"}],
            "interface/wireless/registration-table": self.wireless_clients,
        }
        if endpoint in mapping:
            return mapping[endpoint]
        if endpoint in self._collections():
            return self._collections()[endpoint]
        raise RouterOSError(f"Unknown endpoint {endpoint}", 404)

    def put(self, endpoint, json_body=None):
        self._seq += 1
        created = {".id": f"*{self._seq}", **(json_body or {})}
        if endpoint in self._collections():
            self._collections()[endpoint].append(created)
        if endpoint == "interface/wireless/security-profiles":
            return {k: v for k, v in created.items() if k != "wpa2-pre-shared-key"}
        if endpoint == "user":
            return {k: v for k, v in created.items() if k != "password"}
        return created

    def patch(self, endpoint, json_body=None):
        menu, item_id = endpoint.rsplit("/", 1)
        col = self._collections().get(menu, [])
        for row in col:
            if row.get(".id") == item_id:
                row.update(json_body or {})
                return row
        raise RouterOSError("Not found", 404)

    def post(self, endpoint, json_body=None):
        if endpoint == "system/identity/set":
            self.identity["name"] = (json_body or {}).get("name", "")
        return {}

    def delete(self, endpoint):
        menu, item_id = endpoint.rsplit("/", 1)
        col = self._collections().get(menu, [])
        for idx, row in enumerate(col):
            if row.get(".id") == item_id:
                col.pop(idx)
                return {}
        raise RouterOSError("Not found", 404)


class FlaskApiTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            config_override={"MIKROTIK_HOST": "192.168.22.1", "TESTING": True},
            client=FakeRouterOSClient(),
        )
        self.client = self.app.test_client()

    def test_dashboard_and_rest_crud_modules(self):
        root = self.client.get("/")
        self.assertEqual(root.status_code, 200)
        self.assertIn(b'data-router-ip="192.168.22.1"', root.data)
        self.assertEqual(root.headers.get("X-Content-Type-Options"), "nosniff")

        self.assertEqual(self.client.get("/rest/health").status_code, 200)
        self.assertEqual(self.client.get("/api/health").status_code, 200)

        # IP Address CRUD
        ip_create = self.client.post("/rest/ip-addresses", json={"address": "10.10.10.1/24", "interface": "ether2"})
        self.assertEqual(ip_create.status_code, 201)
        ip_id = ip_create.get_json()["data"]["id"]
        self.assertEqual(self.client.patch(f"/rest/ip-addresses/{ip_id}", json={"disabled": True}).status_code, 200)
        self.assertEqual(self.client.delete(f"/rest/ip-addresses/{ip_id}").status_code, 200)

        # Bandwidth Simple Queues CRUD
        q_create = self.client.post("/rest/bandwidth/queues", json={"name": "limit-port4", "target": "ether4", "upload_limit": "5M", "download_limit": "10M"})
        self.assertEqual(q_create.status_code, 201)
        q_id = q_create.get_json()["data"]["id"]
        self.assertEqual(self.client.patch(f"/rest/bandwidth/queues/{q_id}", json={"upload_limit": "2M", "download_limit": "8M"}).status_code, 200)
        self.assertEqual(self.client.delete(f"/rest/bandwidth/queues/{q_id}").status_code, 200)

        # Wireless CRUD
        w_get = self.client.get("/rest/wireless")
        self.assertEqual(w_get.status_code, 200)
        self.assertEqual(len(w_get.get_json()["data"]["interfaces"]), 1)

        sec_create = self.client.post("/rest/wireless/security-profiles", json={"name": "wifi-wpa2", "mode": "dynamic-keys", "password": "PasswordWifi123"})
        self.assertEqual(sec_create.status_code, 201)
        sec_id = sec_create.get_json()["data"]["id"]

        w_patch = self.client.patch("/rest/wireless/interfaces/*W1", json={"ssid": "GedangGoreng-WiFi", "security_profile": "wifi-wpa2"})
        self.assertEqual(w_patch.status_code, 200)
        self.assertEqual(w_patch.get_json()["data"]["ssid"], "GedangGoreng-WiFi")
        self.assertEqual(self.client.delete(f"/rest/wireless/security-profiles/{sec_id}").status_code, 200)


if __name__ == "__main__":
    unittest.main()
