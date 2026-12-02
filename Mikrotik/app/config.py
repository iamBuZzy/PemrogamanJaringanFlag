"""Konfigurasi MNMS dan normalisasi path sertifikat."""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def get_tls_verify_value():
    value = os.getenv("MIKROTIK_VERIFY_TLS", "certs/mnms-ca.crt").strip()
    if value.lower() in {"false", "0", "no", "off"}:
        return False  # hanya untuk troubleshooting sementara di lab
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
    MIKROTIK_USERNAME = os.getenv("MIKROTIK_USERNAME", "").strip()
    MIKROTIK_PASSWORD = os.getenv("MIKROTIK_PASSWORD", "")
    MIKROTIK_VERIFY_TLS = get_tls_verify_value()
    MIKROTIK_TIMEOUT = float(os.getenv("MIKROTIK_TIMEOUT", "8"))
