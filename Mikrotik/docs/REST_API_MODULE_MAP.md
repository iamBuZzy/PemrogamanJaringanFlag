# MNMS Node.js Express REST API Module Map

Frontend (`public/js/dashboard.js`) hanya memanggil **REST API JavaScript buatan sendiri** di Node.js Express (`/api/*`). Backend Express bertindak sebagai middleware yang meneruskan permintaan HTTP/HTTPS JSON REST ke MikroTik RouterOS v7 (`https://192.168.22.1/rest/...`) menggunakan kredensial di `.env`, **tanpa memakai MikroTik Native/Binary API (port 8728/8729)**.

| Modul MNMS | Endpoint Express (`/api/*`) | RouterOS HTTPS REST (`/rest/...`) | Operasi |
|---|---|---|---|
| Health | `GET /api/health` | — | Healthcheck server Express |
| Overview | `GET /api/dashboard` | `GET /system/resource`, `/system/identity`, `/interface` | Read |
| Interfaces | `GET /api/interfaces`<br>`PATCH /api/interfaces/:id` | `GET /interface`<br>`PATCH /interface/:id` | Read, Update (nama, MTU, comment, enable/disable) |
| IP Address | `GET /api/ip-addresses`<br>`POST /api/ip-addresses`<br>`PATCH /api/ip-addresses/:id`<br>`DELETE /api/ip-addresses/:id` | `GET /ip/address`<br>`PUT /ip/address`<br>`PATCH /ip/address/:id`<br>`DELETE /ip/address/:id` | Full Live CRUD |
| DHCP Server | `GET /api/dhcp`<br>`POST/PATCH/DELETE /api/dhcp/servers[/:id]`<br>`POST/PATCH/DELETE /api/dhcp/networks[/:id]`<br>`POST/PATCH/DELETE /api/dhcp/leases[/:id]`<br>`POST /api/dhcp/leases/:id/make-static` | `/ip/dhcp-server`<br>`/ip/dhcp-server/network`<br>`/ip/dhcp-server/lease`<br>`POST /ip/dhcp-server/lease/make-static` | Full Live CRUD + Make Static |
| Bandwidth | `GET /rest/bandwidth`<br>`GET/POST/PATCH/DELETE /rest/bandwidth/queues[/:id]` | `GET /interface` (live rate)<br>`GET/PUT/PATCH/DELETE /queue/simple` | Read + Full Limit Bandwidth CRUD |
| Wireless | `GET /rest/wireless`<br>`PATCH /rest/wireless/interfaces/:id`<br>`POST/PATCH/DELETE /rest/wireless/security-profiles[/:id]` | `/interface/wireless`<br>`/interface/wireless/security-profiles`<br>`/interface/wireless/registration-table` | Read + Wi-Fi SSID & Password CRUD |
| Firewall | `GET /api/firewall`<br>`POST/PATCH/DELETE /api/firewall/filter[/:id]`<br>`POST/PATCH/DELETE /api/firewall/nat[/:id]` | `/ip/firewall/filter`<br>`/ip/firewall/nat` | Full Live CRUD |
| Routing | `GET /api/routes`<br>`POST /api/routes`<br>`PATCH /api/routes/:id`<br>`DELETE /api/routes/:id` | `GET/PUT/PATCH/DELETE /ip/route` | Full Live CRUD (Static Route) |
| Router Information & Users | `GET /api/system`<br>`PATCH /api/system/identity`<br>`POST/PATCH/DELETE /api/system/users[/:id]` | `POST /system/identity/set`<br>`GET/PUT/PATCH/DELETE /user` | Read + Update Identity + User CRUD |
| Connection | `GET /api/connection` | `GET /system/identity` | Connectivity Check |

## Persyaratan Akun MikroTik (.env)

Agar semua fitur CRUD berjalan di MikroTik fisik (`192.168.22.1`), akun RouterOS yang diisi pada `.env` hanya memerlukan policy:
- `read`, `write`, `rest-api` (service `api` port 8728/8729 maupun policy `api` **tidak diperlukan** dan boleh dinonaktifkan)
- `policy` (tambahan jika ingin menambah/mengubah/menghapus User RouterOS di menu Router Information)
