"""HTTP/HTTPS REST client untuk MikroTik RouterOS v7 (Full CRUD, tanpa Native API)."""
import threading
from urllib.parse import quote

import requests
from requests import exceptions as request_exceptions
from requests.adapters import HTTPAdapter


class RouterOSError(Exception):
    """RouterOS REST error dengan HTTP status code untuk Flask."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


class RouterOSClient:
    """Client HTTPS JSON REST dengan 1 koneksi Keep-Alive persisten agar ringan di hAP lite."""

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
        self.timeout = max(float(config.get("MIKROTIK_TIMEOUT", 30)), 30.0)
        self.verify_tls = config.get("MIKROTIK_VERIFY_TLS", True)
        self._auth = (username, password)
        self._lock = threading.Lock()
        self.session = self._create_session()

    def _create_session(self):
        session = requests.Session()
        session.auth = self._auth
        session.headers.update({
            "Accept": "application/json",
            "Connection": "keep-alive",
            "User-Agent": "MNMS-Flask/2.0",
        })
        adapter = HTTPAdapter(pool_connections=1, pool_maxsize=1)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def _reset_session(self):
        try:
            self.session.close()
        except Exception:
            pass
        self.session = self._create_session()

    @staticmethod
    def _safe_endpoint(endpoint: str) -> str:
        endpoint = endpoint.strip("/")
        return "/".join(quote(part, safe="*") for part in endpoint.split("/") if part)

    @staticmethod
    def _decode_response(response):
        if response.status_code == 204 or not response.text or not response.text.strip():
            return {}
        try:
            return response.json()
        except ValueError as exc:
            raise RouterOSError("Respons dari MikroTik bukan JSON yang valid.") from exc

    @staticmethod
    def _extract_detail(response) -> str:
        try:
            payload = response.json()
            if isinstance(payload, dict):
                parts = [str(payload.get(k, "")).strip() for k in ("detail", "message", "error")]
                return " — ".join(p for p in parts if p)
        except ValueError:
            pass
        return ""

    def _raise_http_error(self, response):
        if response.status_code == 401:
            raise RouterOSError("Login ke MikroTik gagal. Periksa username dan password di .env.", 401)
        if response.status_code == 403:
            raise RouterOSError(
                "Akses ditolak. Pastikan akun RouterOS memiliki policy read, write, dan rest-api.",
                403,
            )
        if response.status_code == 404:
            detail = self._extract_detail(response)
            msg = f"Data atau menu tidak ditemukan di MikroTik: {detail}" if detail else "Data atau menu tidak ditemukan di MikroTik."
            raise RouterOSError(msg, 404)
        if response.status_code >= 400:
            detail = self._extract_detail(response)
            message = f"MikroTik mengembalikan HTTP {response.status_code}."
            if detail:
                message = f"{message} {detail}"
            raise RouterOSError(message, response.status_code if response.status_code < 500 else 502)

    def _execute(self, method: str, endpoint: str, *, params=None, json_body=None):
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
            self._reset_session()
            raise RouterOSError("Koneksi ke MikroTik timeout. Periksa jaringan, IP, dan layanan www-ssl.", 504) from exc
        except request_exceptions.ConnectionError as exc:
            raise RouterOSError("Tidak dapat menjangkau MikroTik. Periksa koneksi jaringan dan IP router.") from exc
        except request_exceptions.RequestException as exc:
            raise RouterOSError("Terjadi kesalahan saat mengirim request ke MikroTik.") from exc

    def _request(self, method: str, endpoint: str, *, params=None, json_body=None):
        with self._lock:
            try:
                return self._execute(method, endpoint, params=params, json_body=json_body)
            except RouterOSError as exc:
                if method == "GET" and (
                    "session closed" in str(exc).lower()
                    or "tidak dapat menjangkau" in str(exc).lower()
                ):
                    self._reset_session()
                    return self._execute(method, endpoint, params=params, json_body=json_body)
                raise

    def warmup(self) -> bool:
        try:
            self.get("system/identity")
            return True
        except Exception:
            return False

    def verify_credentials(self, username: str, password: str) -> dict:
        clean_user = str(username or "").strip()
        if not clean_user or password is None or password == "":
            raise RouterOSError("Username dan password MikroTik wajib diisi.", 400)

        url = f"{self.base_url}/system/identity"
        try:
            response = requests.get(
                url,
                auth=(clean_user, password),
                headers={
                    "Accept": "application/json",
                    "User-Agent": "MNMS-Flask/2.0",
                },
                timeout=self.timeout,
                verify=self.verify_tls,
            )
            if response.status_code == 401:
                raise RouterOSError("Username atau password MikroTik salah.", 401)
            if response.status_code == 403:
                raise RouterOSError(
                    "Akun MikroTik tidak memiliki izin REST API (policy read dan rest-api).",
                    403,
                )
            self._raise_http_error(response)
            data = self._decode_response(response)
            router_name = data.get("name", "MikroTik") if isinstance(data, dict) else "MikroTik"
            return {"username": clean_user, "router_identity": router_name}
        except RouterOSError:
            raise
        except request_exceptions.SSLError as exc:
            raise RouterOSError("Verifikasi TLS ke MikroTik gagal. Periksa sertifikat CA router.", 502) from exc
        except request_exceptions.Timeout as exc:
            raise RouterOSError("Koneksi ke MikroTik timeout. Router tidak merespons.", 504) from exc
        except request_exceptions.ConnectionError as exc:
            raise RouterOSError("Router tidak terhubung atau tidak dapat dijangkau.", 502) from exc
        except request_exceptions.RequestException as exc:
            raise RouterOSError("Gagal menghubungi MikroTik untuk verifikasi login.", 502) from exc

    def get(self, endpoint: str, params=None):
        return self._request("GET", endpoint, params=params)

    def post(self, endpoint: str, json_body=None):
        return self._request("POST", endpoint, json_body=json_body or {})

    def put(self, endpoint: str, json_body=None):
        return self._request("PUT", endpoint, json_body=json_body or {})

    def patch(self, endpoint: str, json_body=None):
        return self._request("PATCH", endpoint, json_body=json_body or {})

    def delete(self, endpoint: str):
        return self._request("DELETE", endpoint)

    def monitor_traffic(self, interface_names):
        names = [str(name).strip() for name in (interface_names or []) if str(name).strip()]
        if not names:
            return []
        payload = {
            "interface": ",".join(names),
            "once": "",
            ".proplist": "name,rx-bits-per-second,tx-bits-per-second,rx-packets-per-second,tx-packets-per-second",
        }
        result = self.post("interface/monitor-traffic", payload)
        if isinstance(result, dict):
            return [result]
        return result if isinstance(result, list) else []
