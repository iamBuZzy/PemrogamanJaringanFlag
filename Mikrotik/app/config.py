"""Memuat konfigurasi aplikasi dan koneksi MikroTik."""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _tls_verify_value():
    """Ubah nilai .env menjadi boolean atau path CA yang absolut."""
    value = os.getenv("MIKROTIK_VERIFY_TLS", "certs/mnms-ca.crt").strip()
    if value.lower() in {"false", "0", "no", "off"}:
        # Hanya untuk troubleshooting sementara. Jangan dipakai pada penggunaan normal.
        return False
    if value.lower() in {"true", "1", "yes", "on"}:
        return True

    path = Path(value)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return str(path)


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "development-only-change-this")

    MIKROTIK_SCHEME = os.getenv("MIKROTIK_SCHEME", "https").strip().lower()
    MIKROTIK_HOST = os.getenv("MIKROTIK_HOST", "192.168.22.1").strip()
    MIKROTIK_PORT = int(os.getenv("MIKROTIK_PORT", "443"))
    MIKROTIK_USERNAME = os.getenv("MIKROTIK_USERNAME", "mnms-app")
    MIKROTIK_PASSWORD = os.getenv("MIKROTIK_PASSWORD", "")
    MIKROTIK_VERIFY_TLS = _tls_verify_value()
    MIKROTIK_TIMEOUT = float(os.getenv("MIKROTIK_TIMEOUT", "8"))

    @classmethod
    def validate(cls):
        if cls.MIKROTIK_SCHEME not in {"http", "https"}:
            raise ValueError("MIKROTIK_SCHEME harus http atau https.")
        if not cls.MIKROTIK_HOST:
            raise ValueError("MIKROTIK_HOST belum diisi di file .env.")
        if not cls.MIKROTIK_USERNAME or not cls.MIKROTIK_PASSWORD:
            raise ValueError(
                "Isi MIKROTIK_USERNAME dan MIKROTIK_PASSWORD di file .env."
            )
        if cls.MIKROTIK_SCHEME == "https" and cls.MIKROTIK_VERIFY_TLS is False:
            # Tetap diperbolehkan untuk troubleshooting, tetapi beri peringatan.
            import warnings
            warnings.warn(
                "Verifikasi sertifikat TLS dimatikan. Gunakan hanya sementara di lab.",
                RuntimeWarning,
            )
