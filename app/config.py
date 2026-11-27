import os
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _env(name, default=""):
    """Nilai kosong di .env dianggap memakai default."""
    return (os.getenv(name) or "").strip() or default


ENVIROMUX_HOST = _env("ENVIROMUX_HOST", "192.168.6.4")
ENVIROMUX_USER = _env("ENVIROMUX_USER")
ENVIROMUX_PASS = _env("ENVIROMUX_PASS")

# Nama sensor persis seperti kolom Description di halaman Summary E-16D
SENSOR_SUHU = _env("SENSOR_SUHU", "Internal Temperature")
SENSOR_KELEMBABAN = _env("SENSOR_KELEMBABAN", "Internal Humidity")
RACKS = [
    (_env(f"SENSOR_RACK{i}_SUHU", f"Temperature Rack #{i}"),
     _env(f"SENSOR_RACK{i}_LEMBAB", f"Humidity Rack #{i}"))
    for i in range(1, 5)
]

SCHEDULE = [t.strip() for t in _env("SCHEDULE", "06:00,09:00,12:00,15:00,18:00,21:00,23:59").split(",") if t.strip()]
SORE_MULAI_JAM = int(_env("SORE_MULAI_JAM", "12"))
TZ = ZoneInfo(_env("TIMEZONE", "Asia/Jakarta"))

WEB_HOST = _env("WEB_HOST", "127.0.0.1")
WEB_PORT = int(_env("WEB_PORT", "8080"))
DASHBOARD_PASSWORD = _env("DASHBOARD_PASSWORD")
# Keluar otomatis setelah sekian menit tanpa aktivitas (refresh otomatis tidak dihitung)
SESI_MENIT = int(_env("SESI_MENIT", "5"))

DB_PATH = BASE_DIR / "data" / "pencatatan.db"
