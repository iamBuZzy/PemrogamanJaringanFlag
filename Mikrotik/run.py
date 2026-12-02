
from pathlib import Path
import os

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent

# Membaca konfigurasi .env
load_dotenv(ROOT_DIR / ".env")

from app import create_app

app = create_app()


if __name__ == "__main__":

    host = os.getenv("APP_HOST", "0.0.0.0")
    port = int(os.getenv("APP_PORT", "5000"))

    # Debug harus OFF ketika diakses melalui jaringan LAN
    debug = (
        os.getenv("FLASK_DEBUG", "false")
        .strip()
        .lower() == "true"
    )

    # Sertifikat HTTPS untuk dashboard MNMS
    sertifikat = ROOT_DIR / "certs" / "mnms-web.crt"
    private_key = ROOT_DIR / "certs" / "mnms-web.key"

    if not sertifikat.exists():
        raise FileNotFoundError(
            f"Sertifikat tidak ditemukan: {sertifikat}"
        )

    if not private_key.exists():
        raise FileNotFoundError(
            f"Private key tidak ditemukan: {private_key}"
        )

    print("=" * 55)
    print("MNMS - MikroTik Network Management System")
    print(f"HTTPS Server : {host}:{port}")
    print("TLS          : ENABLED")
    print("Debug        : OFF" if not debug else "Debug        : ON")
    print("=" * 55)

    app.run(
        host=host,
        port=port,
        debug=debug,
        ssl_context=(
            str(sertifikat),
            str(private_key)
        )
    )
