"""Client sederhana untuk RouterOS REST API."""
from urllib.parse import quote

import requests
from requests import exceptions as request_exceptions


class RouterOSError(Exception):
    """Error komunikasi ke RouterOS dengan HTTP status untuk Flask."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


class RouterOSClient:
    def __init__(self, config):
        # app.config Flask berbentuk dictionary, jadi ambil nilai dengan .get().
        scheme = str(config.get("MIKROTIK_SCHEME", "https")).lower()
        host = str(config.get("MIKROTIK_HOST", "")).strip()
        port = int(config.get("MIKROTIK_PORT", 443))
        username = str(config.get("MIKROTIK_USERNAME", "")).strip()
        password = str(config.get("MIKROTIK_PASSWORD", ""))

        if scheme not in {"http", "https"}:
            raise ValueError("MIKROTIK_SCHEME harus http atau https.")
        if not host:
            raise ValueError("MIKROTIK_HOST belum diisi di file .env.")
        if not username or not password:
            raise ValueError(
                "Isi MIKROTIK_USERNAME dan MIKROTIK_PASSWORD di file .env."
            )

        self.base_url = f"{scheme}://{host}:{port}/rest"
        self.timeout = float(config.get("MIKROTIK_TIMEOUT", 8))
        self.verify_tls = config.get("MIKROTIK_VERIFY_TLS", True)

        self.session = requests.Session()
        self.session.auth = (username, password)
        self.session.headers.update({
            "Accept": "application/json",
            "User-Agent": "MNMS/1.0",
        })

    def get(self, endpoint: str):
        """Mengambil resource REST API. Saat ini client hanya menyediakan GET."""
        # Endpoint berasal dari kode server, bukan langsung dari input pengguna.
        endpoint = endpoint.strip("/")
        safe_endpoint = "/".join(quote(part, safe="") for part in endpoint.split("/"))
        url = f"{self.base_url}/{safe_endpoint}"

        try:
            response = self.session.get(
                url,
                timeout=self.timeout,
                verify=self.verify_tls,
            )
            if response.status_code == 401:
                raise RouterOSError(
                    "Autentikasi gagal. Periksa username dan password MikroTik di .env.",
                    502,
                )
            if response.status_code == 403:
                raise RouterOSError(
                    "Akses ditolak. Periksa policy user MikroTik (read dan rest-api).",
                    502,
                )
            if response.status_code >= 400:
                raise RouterOSError(
                    f"MikroTik mengembalikan HTTP {response.status_code}.", 502
                )

            try:
                return response.json()
            except ValueError as exc:
                raise RouterOSError(
                    "Respons MikroTik bukan JSON yang valid.", 502
                ) from exc

        except RouterOSError:
            raise
        except request_exceptions.SSLError as exc:
            raise RouterOSError(
                "Verifikasi sertifikat HTTPS gagal. Periksa file CA di certs/ dan nama IP pada sertifikat.",
                502,
            ) from exc
        except request_exceptions.Timeout as exc:
            raise RouterOSError(
                "Koneksi ke MikroTik timeout. Periksa IP, jaringan, dan layanan www-ssl.",
                504,
            ) from exc
        except request_exceptions.ConnectionError as exc:
            raise RouterOSError(
                "Tidak dapat terhubung ke MikroTik. Periksa IP dan koneksi jaringan.",
                502,
            ) from exc
        except request_exceptions.RequestException as exc:
            raise RouterOSError(
                "Terjadi kesalahan saat mengirim request ke MikroTik.", 502
            ) from exc
