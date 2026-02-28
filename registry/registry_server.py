import threading
import time
from dataclasses import dataclass, field
from socketserver import ThreadingMixIn
from xmlrpc.server import SimpleXMLRPCRequestHandler, SimpleXMLRPCServer

from common.config import DEFAULT_HEARTBEAT_TTL, REGISTRY_HOST, REGISTRY_PORT


@dataclass
class ServiceInstance:
    service_name: str
    instance_id: str
    host: str
    port: int
    ttl_seconds: int
    metadata: dict = field(default_factory=dict)
    expires_at: float = field(default=0.0)


class RegistryState:
    def __init__(self) -> None:
        self._services: dict[str, dict[str, ServiceInstance]] = {}
        self._lock = threading.Lock()

    def register(
        self,
        service_name: str,
        instance_id: str,
        host: str,
        port: int,
        ttl_seconds: int,
        metadata: dict | None = None,
    ) -> dict:
        metadata = metadata or {}
        ttl_seconds = int(ttl_seconds or DEFAULT_HEARTBEAT_TTL)
        now = time.time()
        instance = ServiceInstance(
            service_name=service_name,
            instance_id=instance_id,
            host=host,
            port=int(port),
            ttl_seconds=ttl_seconds,
            metadata=metadata,
            expires_at=now + ttl_seconds,
        )
        with self._lock:
            self._services.setdefault(service_name, {})[instance_id] = instance
        return {"ok": True, "message": "serviço registrado", "instance_id": instance_id}

    def heartbeat(self, service_name: str, instance_id: str) -> dict:
        with self._lock:
            service_map = self._services.get(service_name, {})
            instance = service_map.get(instance_id)
            if not instance:
                return {"ok": False, "message": "instância não encontrada"}
            instance.expires_at = time.time() + instance.ttl_seconds
        return {"ok": True, "message": "heartbeat atualizado"}

    def discover(self, service_name: str) -> dict:
        now = time.time()
        with self._lock:
            alive_instances = []
            service_map = self._services.get(service_name, {})
            for instance_id, instance in list(service_map.items()):
                if instance.expires_at < now:
                    del service_map[instance_id]
                    continue
                alive_instances.append(
                    {
                        "instance_id": instance.instance_id,
                        "host": instance.host,
                        "port": instance.port,
                        "metadata": instance.metadata,
                    }
                )
        return {"ok": True, "instances": alive_instances}

    def cleanup_expired(self) -> None:
        now = time.time()
        with self._lock:
            for service_name in list(self._services.keys()):
                service_map = self._services[service_name]
                for instance_id, instance in list(service_map.items()):
                    if instance.expires_at < now:
                        del service_map[instance_id]
                if not service_map:
                    del self._services[service_name]


class ThreadedXMLRPCServer(ThreadingMixIn, SimpleXMLRPCServer):
    daemon_threads = True


class RequestHandler(SimpleXMLRPCRequestHandler):
    rpc_paths = ("/RPC2",)


class RegistryRPC:
    def __init__(self, state: RegistryState) -> None:
        self.state = state

    def register_service(
        self,
        service_name: str,
        instance_id: str,
        host: str,
        port: int,
        ttl_seconds: int = DEFAULT_HEARTBEAT_TTL,
        metadata: dict | None = None,
    ) -> dict:
        return self.state.register(service_name, instance_id, host, port, ttl_seconds, metadata)

    def heartbeat(self, service_name: str, instance_id: str) -> dict:
        return self.state.heartbeat(service_name, instance_id)

    def discover(self, service_name: str) -> dict:
        return self.state.discover(service_name)

    def ping(self) -> dict:
        return {"ok": True, "message": "registry online", "timestamp": time.time()}


def start_registry(host: str = REGISTRY_HOST, port: int = REGISTRY_PORT) -> None:
    state = RegistryState()
    registry_rpc = RegistryRPC(state)

    def cleaner() -> None:
        while True:
            time.sleep(1)
            state.cleanup_expired()

    threading.Thread(target=cleaner, daemon=True).start()

    with ThreadedXMLRPCServer((host, port), requestHandler=RequestHandler, allow_none=True, logRequests=False) as server:
        server.register_introspection_functions()
        server.register_instance(registry_rpc)
        print(f"[Registry] ativo em {host}:{port}")
        server.serve_forever()


if __name__ == "__main__":
    start_registry()
