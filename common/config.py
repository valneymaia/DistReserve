import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "distreserve.db"

REGISTRY_HOST = "127.0.0.1"
REGISTRY_PORT = 9000

BOOKING_SERVICE_NAME = "booking_service"
BOOKING_HOST = "127.0.0.1"
BOOKING_PORT = 9100

WEB_HOST = os.getenv("WEB_HOST", "0.0.0.0")
WEB_PORT = int(os.getenv("WEB_PORT", "5000"))

DEFAULT_HEARTBEAT_TTL = 12
DEFAULT_HEARTBEAT_INTERVAL = 4

SLOT_START_HOUR = 8
SLOT_END_HOUR = 18
SLOT_INTERVAL_MINUTES = 60
