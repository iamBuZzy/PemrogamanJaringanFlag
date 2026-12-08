"""Konfigurasi MNMS Flask dan normalisasi path sertifikat."""
from datetime import timedelta
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _resolve_path(raw_path: str) -> Path:
    path = Path(raw_path)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path


def get_tls_verify_value():
    value = os.getenv("MIKROTIK_VERIFY_TLS", "certs/mnms-ca.crt").strip()
    lower = value.lower()
    if lower in {"false", "0", "no", "off"}:
        return False  # hanya untuk troubleshooting sementara di lab
    if lower in {"true", "1", "yes", "on"}:
        return True
    return str(_resolve_path(value))


def get_web_https_config():
    cert_path = _resolve_path(os.getenv("APP_TLS_CERT", "certs/mnms-web.crt").strip())
    key_path = _resolve_path(os.getenv("APP_TLS_KEY", "certs/mnms-web.key").strip())
    mode = os.getenv("APP_HTTPS", "auto").strip().lower()
    if mode in {"true", "1", "yes", "on"}:
        enabled = True
    elif mode in {"false", "0", "no", "off"}:
        enabled = False
    else:
        enabled = cert_path.exists() and key_path.exists()
    return enabled, str(cert_path), str(key_path)


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "development-only-change-this")
    APP_HOST = os.getenv("APP_HOST", "0.0.0.0").strip()
    APP_PORT = int(os.getenv("APP_PORT", "5000"))
    DEBUG = os.getenv("FLASK_DEBUG", "false").strip().lower() == "true"

    MIKROTIK_SCHEME = os.getenv("MIKROTIK_SCHEME", "https").strip().lower()
    MIKROTIK_HOST = os.getenv("MIKROTIK_HOST", "192.168.22.1").strip()
    MIKROTIK_PORT = int(os.getenv("MIKROTIK_PORT", "443"))
    MIKROTIK_USERNAME = os.getenv("MIKROTIK_USERNAME", "").strip()
    MIKROTIK_PASSWORD = os.getenv("MIKROTIK_PASSWORD", "")
    MIKROTIK_VERIFY_TLS = get_tls_verify_value()
    MIKROTIK_TIMEOUT = max(float(os.getenv("MIKROTIK_TIMEOUT", "30")), 30.0)

    PERMANENT_SESSION_LIFETIME = timedelta(minutes=max(int(os.getenv("SESSION_LIFETIME_MINUTES", "60")), 1))
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = get_web_https_config()[0]
    SESSION_REFRESH_EACH_REQUEST = True
