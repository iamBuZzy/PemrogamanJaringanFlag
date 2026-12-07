# MNMS — MikroTik Network Management System (v2.0 Python Flask · Full CRUD REST API)

Dashboard manajemen & monitoring jaringan MikroTik berbasis **Python Flask REST API** + HTML/CSS/JavaScript + Bootstrap 5.

Seluruh komunikasi menggunakan **100% HTTP/HTTPS JSON REST API** (tanpa MikroTik Native/Binary API port `8728`/`8729`):
- **Frontend (`public/js/dashboard.js`)** memanggil REST API internal Flask (`/rest/*`) menggunakan `fetch()`.
- **Backend (`app/routes/api.py` → `app/integrations/routeros_client.py`)** meneruskan operasi `GET`, `PUT`, `PATCH`, `DELETE` ke MikroTik melalui HTTPS (`443`) dengan koneksi Keep-Alive tunggal yang ringan.

## Fitur Utama
- **Overview**: CPU, RAM, uptime, identitas router, dan ringkasan interface.
- **Interfaces**: Monitoring & edit nama, MTU, comment, serta Enable/Disable.
- **IP Address**: Full Live CRUD (`/rest/ip-addresses`).
- **DHCP Server**: Full Live CRUD untuk DHCP Server, Network, dan Lease (termasuk *Make Static*).
- **Bandwidth**: Live RX/TX traffic monitor + **Atur Limit Bandwidth per Port** (Simple Queues `/queue/simple`).
- **Wireless**: Kelola SSID Wi-Fi, band, status, Security Profile (password WPA2), dan pantau client HP/laptop yang terhubung.
- **Firewall & Routing**: Full Live CRUD Filter Rules, NAT Rules, dan Static Routes.
- **Router Information**: Edit Router Identity dan kelola RouterOS Users.

## Cara Menjalankan
```powershell
cd d:\PemrogamanJaringanFlag\Mikrotik
pip install -r requirements.txt
python run.py
```
Atau klik dua kali **`start.bat`**.

## Akses dari Handphone / Laptop Lain (Port 4 / Wi-Fi)
1. Pastikan **Windows Firewall** laptop server mengizinkan TCP port **`5000`** pada profil `Private`.
2. Hubungkan HP ke Wi-Fi MikroTik (atau laptop lain ke `ether4` yang berada dalam `bridgeLocal` / jaringan router).
3. Buka browser di HP/laptop lain dan akses: **`https://<IP-LAN-Laptop-Server>:5000`** (contoh: `https://192.168.22.145:5000`).

## Pengujian Otomatis
```powershell
python -m unittest discover -s tests
```
