# MNMS RouterOS REST API Module Map

| MNMS module | RouterOS REST resource / command | Operation |
|---|---|---|
| Overview | `/system/resource`, `/system/identity`, `/interface` | GET |
| Interfaces | `/interface` | GET |
| IP Address | `/ip/address` | GET |
| DHCP Server | `/ip/dhcp-server`, `/ip/dhcp-server/network`, `/ip/dhcp-server/lease` | GET |
| Bandwidth | `/interface` then `/interface/monitor-traffic` with `once` | GET + read-only command sample |
| Firewall | `/ip/firewall/filter`, `/ip/firewall/nat` | GET |
| Routing | `/routing/route` | GET |
| Router Information | `/system/identity`, `/system/resource`, `/system/clock`, `/system/package`, `/user`, `/user/group` | GET |
| Connection | `/system/identity` | GET connectivity check |

## Read-only and permission notes

The app only requests read fields. User listings specify a `.proplist` that excludes passwords and other secret fields. The only POST is the RouterOS `monitor-traffic` command with `once=""`, documented as returning a single sample; it is not a configuration write. There are no `PUT`, `PATCH`, or `DELETE` operations in the client.

If a table is empty, the router may not have entries configured for that menu. If RouterOS returns HTTP 401/403, check the read-only account's credentials and the policies required to read that menu or run `monitor-traffic`.
