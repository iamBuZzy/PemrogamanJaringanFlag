# MNMS — MikroTik Network Management System

Dashboard monitoring profesional berbasis Flask + HTML/CSS/JavaScript + Bootstrap 5, terhubung ke MikroTik RouterOS v7 melalui REST API HTTPS.

## Penting: IP MikroTik vs IP komputer

- `192.168.22.1` adalah IP MikroTik. Flask menggunakan alamat ini untuk membaca RouterOS REST API.
- Halaman dashboard dilayani oleh komputer/laptop yang menjalankan Flask.
- Karena `APP_HOST=0.0.0.0`, perangkat lain di jaringan LAN dapat membuka dashboard melalui **IP komputer + port 5000**.
- Contoh: jika IP komputer adalah `192.168.22.10`, buka `http://192.168.22.10:5000`.
- Jangan membuka `http://192.168.22.1:5000` kecuali aplikasi Flask benar-benar berjalan di perangkat dengan IP tersebut. Jangan arahkan browser ke `https://192.168.22.1/rest` untuk dashboard; itu endpoint API router.

RouterOS hAP lite menjalankan RouterOS, bukan server Flask. Jadi aplikasi Flask tetap berjalan di laptop/PC, sedangkan laptop/PC mengakses router melalui IP MikroTik.

## Struktur

```text
mnms-lan-dashboard/
├── app/
│   ├── __init__.py                 # Application factory, inisialisasi service dan Blueprint
│   ├── config.py                   # Membaca konfigurasi MikroTik dan path CA
│   ├── routes/
│   │   ├── pages.py                # Halaman dashboard
│   │   └── api.py                  # Endpoint JSON internal untuk frontend
│   ├── integrations/
│   │   └── routeros_client.py      # HTTP GET ke RouterOS REST API melalui HTTPS
│   ├── services/
│   │   └── mikrotik_service.py     # Mengolah resource, identity, dan interface
│   ├── templates/dashboard.html    # Struktur UI
│   └── static/
│       ├── css/style.css           # Styling dashboard responsif
│       └── js/dashboard.js         # Fetch data Flask dan memperbarui UI
├── certs/                          # CA publik RouterOS
├── .env.example                    # Template konfigurasi
├── requirements.txt                # Dependensi Python
└── run.py                          # Entry point Flask
```

## Persiapan Windows / PowerShell

1. Ekstrak folder project.
2. Buka folder project di VS Code.
3. Buat dan aktifkan virtual environment:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

4. Buat `.env` dari template:

   ```powershell
   Copy-Item .env.example .env
   ```

5. Buat secret key:

   ```powershell
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

6. Masukkan hasilnya ke `SECRET_KEY` pada `.env`.
7. Isi username dan password RouterOS yang berhasil dipakai saat tes curl.
8. Letakkan CA publik yang menandatangani sertifikat HTTPS MikroTik ke `certs/mnms-ca.crt`.
9. Periksa isi `.env`:

   ```env
   SECRET_KEY=hasil_random_kamu
   APP_HOST=0.0.0.0
   APP_PORT=5000
   FLASK_DEBUG=false
   MIKROTIK_SCHEME=https
   MIKROTIK_HOST=192.168.22.1
   MIKROTIK_PORT=443
   MIKROTIK_USERNAME=akun_routeros_kamu
   MIKROTIK_PASSWORD=password_routeros_kamu
   MIKROTIK_VERIFY_TLS=certs/mnms-ca.crt
   MIKROTIK_TIMEOUT=8
   ```

10. Jalankan:

   ```powershell
   python run.py
   ```

## Membuka dashboard dari LAN

1. Biarkan Flask berjalan di laptop/PC.
2. Jalankan `ipconfig` di komputer tersebut.
3. Cari IPv4 Address pada adapter yang satu jaringan dengan MikroTik, misalnya `192.168.22.10`.
4. Dari komputer itu atau perangkat lain di LAN, buka `http://192.168.22.10:5000` (ganti dengan IP komputer yang sebenarnya).
5. Jika perangkat lain tidak bisa membuka halaman, izinkan TCP port 5000 pada Windows Firewall hanya untuk Private network/LAN. Jangan membuka port tersebut ke jaringan publik.

`0.0.0.0` adalah alamat bind server, bukan alamat yang diketik di browser. `127.0.0.1` hanya dapat diakses dari komputer itu sendiri.

## API aplikasi

- `GET /api/health` — status Flask.
- `GET /api/dashboard` — resource, identity, dan interface MikroTik.
- `GET /api/interfaces` — daftar interface.

## Keamanan dan batasan

- Versi ini **read-only**: RouterOS client hanya menyediakan GET. Belum ada fitur untuk mengubah konfigurasi.
- Gunakan akun RouterOS khusus dengan policy seperlunya, seperti `read` dan `rest-api`.
- Jangan commit file `.env` atau private key sertifikat ke Git.
- Jangan menonaktifkan verifikasi TLS untuk penggunaan normal.
- Server bawaan Flask ini untuk tugas dan pengujian di LAN tepercaya, bukan untuk di-expose langsung ke internet. Untuk akses jarak jauh, gunakan VPN seperti WireGuard dan firewall yang sesuai; jangan publikasikan RouterOS REST API ke internet.
- UI memuat Bootstrap dan font dari CDN. Koneksi internet diperlukan untuk aset CDN, sementara styling utama tersedia secara lokal.

## Catatan fitur

UI menampilkan CPU, RAM, uptime, informasi perangkat, dan interface dari data asli RouterOS. Menu IP Address, DHCP, Bandwidth, dan Firewall ditampilkan sebagai modul pengembangan berikutnya; menu tersebut belum menjalankan operasi konfigurasi.
