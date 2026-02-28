import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from common.config import BOOKING_HOST, REGISTRY_HOST, REGISTRY_PORT
from server.rpc_server import start_booking_server


if __name__ == "__main__":
    start_booking_server(
        host=BOOKING_HOST,
        port=9101,
        registry_host=REGISTRY_HOST,
        registry_port=REGISTRY_PORT,
    )
