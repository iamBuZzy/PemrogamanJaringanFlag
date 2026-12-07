"""Entry point MNMS Python Flask (HTTPS + Full CRUD REST API)."""
import os
from pathlib import Path
import threading

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
load_dotenv(ROOT_DIR / ".env")

from app import create_app
from app.config import get_web_https_config

app = create_app()


def _warmup_router():
    client = app.extensions.get("router_client")
    if client and client.warmup():
        print("[MNMS] Koneksi TLS Keep-Alive ke MikroTik siap.")


if __name__ == "__main__":
    host = app.config.get("APP_HOST", "0.0.0.0")
    port = int(app.config.get("APP_PORT", 5000))
    debug = bool(app.config.get("DEBUG", False))
    https_enabled, cert_path, key_path = get_web_https_config()

    ssl_context = None
    protocol = "http"
    if https_enabled:
        if not Path(cert_path).exists():
            raise FileNotFoundError(f"Sertifikat HTTPS tidak ditemukan: {cert_path}")
        if not Path(key_path).exists():
            raise FileNotFoundError(f"Private key HTTPS tidak ditemukan: {key_path}")
        ssl_context = (cert_path, key_path)
        protocol = "https"

    print("=" * 60)
    print("MNMS - MikroTik Network Management System (Python Flask)")
    print(f"Server URL   : {protocol}://{host}:{port}")
    print(f"Local Access : {protocol}://localhost:{port}")
    print(f"MikroTik API : {app.extensions['router_client'].base_url}")
    print(f"TLS Web      : {'ENABLED' if https_enabled else 'OFF (HTTP LAN)'}")
    print("Mode         : Full CRUD & Monitoring (Pure REST API)")
    print("=" * 60)

    threading.Thread(target=_warmup_router, daemon=True).start()

    app.run(
        host=host,
        port=port,
        debug=debug,
        use_reloader=False,
        threaded=True,
        ssl_context=ssl_context,
    )
