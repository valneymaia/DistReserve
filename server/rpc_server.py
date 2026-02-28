import socket
import threading
import time
from socketserver import ThreadingMixIn
from xmlrpc.client import ServerProxy
from xmlrpc.server import SimpleXMLRPCRequestHandler, SimpleXMLRPCServer

from common.config import (
    BOOKING_HOST,
    BOOKING_PORT,
    BOOKING_SERVICE_NAME,
    DEFAULT_HEARTBEAT_INTERVAL,
    DEFAULT_HEARTBEAT_TTL,
    REGISTRY_HOST,
    REGISTRY_PORT,
)
from server.booking_service import BookingService


class ThreadedXMLRPCServer(ThreadingMixIn, SimpleXMLRPCServer):
    daemon_threads = True


class RequestHandler(SimpleXMLRPCRequestHandler):
    rpc_paths = ("/RPC2",)


class BookingRPCAdapter:
    def __init__(self, booking_service: BookingService) -> None:
        self.service = booking_service

    def ping(self) -> dict:
        return self.service.ping()

    def list_resources(self) -> dict:
        return self.service.list_resources()

    def get_day_schedule(self, resource_id: int, date: str) -> dict:
        return self.service.get_day_schedule(resource_id, date)

    def create_reservation(self, resource_id: int, date: str, slot: str, user_id: str) -> dict:
        return self.service.create_reservation(resource_id, date, slot, user_id)


def _start_heartbeat(
    registry_url: str,
    service_name: str,
    instance_id: str,
    heartbeat_interval: int,
) -> threading.Thread:
    def beat() -> None:
        while True:
            try:
                with ServerProxy(registry_url, allow_none=True) as registry:
                    registry.heartbeat(service_name, instance_id)
            except Exception as exc:
                print(f"[Server] heartbeat falhou: {exc}")
            time.sleep(heartbeat_interval)

    thread = threading.Thread(target=beat, daemon=True)
    thread.start()
    return thread


def start_booking_server(
    host: str = BOOKING_HOST,
    port: int = BOOKING_PORT,
    registry_host: str = REGISTRY_HOST,
    registry_port: int = REGISTRY_PORT,
    ttl_seconds: int = DEFAULT_HEARTBEAT_TTL,
    heartbeat_interval: int = DEFAULT_HEARTBEAT_INTERVAL,
    server_label: str | None = None,
) -> None:
    resolved_label = server_label or ("primary" if int(port) == int(BOOKING_PORT) else "backup")
    booking_service = BookingService(server_instance=resolved_label)
    instance_id = f"{socket.gethostname()}-{host}:{port}"

    registry_url = f"http://{registry_host}:{registry_port}/RPC2"
    with ServerProxy(registry_url, allow_none=True) as registry:
        response = registry.register_service(
            BOOKING_SERVICE_NAME,
            instance_id,
            host,
            int(port),
            int(ttl_seconds),
            {"version": "1.0.0", "label": resolved_label},
        )
        if not response.get("ok"):
            raise RuntimeError(f"Falha ao registrar serviço: {response}")

    _start_heartbeat(registry_url, BOOKING_SERVICE_NAME, instance_id, heartbeat_interval)

    with ThreadedXMLRPCServer((host, port), requestHandler=RequestHandler, allow_none=True, logRequests=False) as server:
        server.register_introspection_functions()
        server.register_instance(BookingRPCAdapter(booking_service))
        print(
            f"[BookingServer] ativo em {host}:{port} | instance_id={instance_id} | label={resolved_label}"
        )
        server.serve_forever()


if __name__ == "__main__":
    start_booking_server()
