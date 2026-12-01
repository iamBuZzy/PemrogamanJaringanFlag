"""Entry point untuk menjalankan aplikasi MNMS."""
from pathlib import Path
import os

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
load_dotenv(ROOT_DIR / ".env")

from app import create_app 

app = create_app()


if __name__ == "__main__":
    host = os.getenv("APP_HOST", "127.0.0.1")
    port = int(os.getenv("APP_PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "false").strip().lower() == "true"

    # Untuk pengembangan lokal. Jangan gunakan debug=True di server publik.
    app.run(host=host, port=port, debug=debug)
