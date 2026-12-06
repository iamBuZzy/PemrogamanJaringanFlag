"""Read-only client for the MikroTik RouterOS REST API."""
from urllib.parse import quote

import requests
from requests import exceptions as request_exceptions


class RouterOSError(Exception):
    """RouterOS REST error with an HTTP status suitable for Flask."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


class RouterOSClient:
    """Small HTTPS client exposing only read operations and one monitor command."""

    def __init__(self, config):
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
            raise ValueError("Isi MIKROTIK_USERNAME dan MIKROTIK_PASSWORD di file .env.")

        self.base_url = f"{scheme}://{host}:{port}/rest"
        self.timeout = float(config.get("MIKROTIK_TIMEOUT", 8))
        self.verify_tls = config.get("MIKROTIK_VERIFY_TLS", True)
        self.session = requests.Session()
        self.session.auth = (username, password)
        self.session.headers.update({"Accept": "application/json", "User-Agent": "MNMS/1.2"})

    @staticmethod
    def _safe_endpoint(endpoint: str) -> str:
        # Encode each path segment without changing the RouterOS menu separators.
        endpoint = endpoint.strip("/")
        return "/".join(quote(part, safe="") for part in endpoint.split("/"))

    @staticmethod
    def _decode_response(response):
        # RouterOS REST replies are JSON; reject HTML or malformed responses clearly.
        try:
            return response.json()
        except ValueError as exc:
            raise RouterOSError("Respons dari MikroTik bukan JSON yang valid.") from exc

    def _raise_http_error(self, response):
        # Give useful messages for the common authentication and permission failures.
        if response.status_code == 401:
            raise RouterOSError("Login ke MikroTik gagal. Periksa username dan password di .env.", 401)
        if response.status_code == 403:
            raise RouterOSError("Akses ditolak. Periksa policy user RouterOS: read dan rest-api.", 403)
        if response.status_code >= 400:
            detail = ""
            try:
                payload = response.json()
                detail = str(payload.get("error", "")) if isinstance(payload, dict) else ""
            except ValueError:
                pass
            message = f"MikroTik mengembalikan HTTP {response.status_code}."
            if detail:
                message = f"{message} {detail}"
            raise RouterOSError(message, response.status_code if response.status_code < 500 else 502)

    def _request(self, method: str, endpoint: str, *, params=None, json_body=None):
        # Reuse the same authenticated TLS session for each RouterOS request.
        url = f"{self.base_url}/{self._safe_endpoint(endpoint)}"
        try:
            response = self.session.request(
                method,
                url,
                params=params,
                json=json_body,
                timeout=self.timeout,
                verify=self.verify_tls,
            )
            self._raise_http_error(response)
            return self._decode_response(response)
        except RouterOSError:
            raise
        except request_exceptions.SSLError as exc:
            raise RouterOSError("Verifikasi TLS gagal. Periksa CA dan SAN sertifikat untuk IP MikroTik.") from exc
        except request_exceptions.Timeout as exc:
            raise RouterOSError("Koneksi ke MikroTik timeout. Periksa jaringan, IP, dan layanan www-ssl.", 504) from exc
        except request_exceptions.ConnectionError as exc:
            raise RouterOSError("Tidak dapat menjangkau MikroTik. Periksa koneksi jaringan dan IP router.") from exc
        except request_exceptions.RequestException as exc:
            raise RouterOSError("Terjadi kesalahan saat mengirim request ke MikroTik.") from exc

    def get(self, endpoint: str, params=None):
        """Read a RouterOS menu (equivalent to print)."""
        return self._request("GET", endpoint, params=params)

    def monitor_traffic(self, interface_names):
        """Read one traffic sample; this POST command does not change configuration."""
        names = [str(name).strip() for name in interface_names if str(name).strip()]
        if not names:
            return []
        # Restrict POST to RouterOS' monitor-traffic command with once="".
        payload = {
            "interface": ",".join(names),
            "once": "",
            ".proplist": "name,rx-bits-per-second,tx-bits-per-second,rx-packets-per-second,tx-packets-per-second",
        }
        result = self._request("POST", "interface/monitor-traffic", json_body=payload)
        if isinstance(result, dict):
            return [result]
        return result if isinstance(result, list) else []
