import random
import time
from dataclasses import dataclass
from enum import Enum
from xmlrpc.client import Fault, ProtocolError, ServerProxy

from common.config import BOOKING_SERVICE_NAME, REGISTRY_HOST, REGISTRY_PORT


class CircuitState(str, Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


@dataclass
class CircuitBreaker:
    failure_threshold: int = 3
    recovery_timeout: float = 8.0
    failures: int = 0
    state: CircuitState = CircuitState.CLOSED
    opened_at: float = 0.0

    def before_request(self) -> bool:
        if self.state == CircuitState.OPEN:
            if (time.time() - self.opened_at) >= self.recovery_timeout:
                self.state = CircuitState.HALF_OPEN
                return True
            return False
        return True

    def on_success(self) -> None:
        self.failures = 0
        self.state = CircuitState.CLOSED

    def on_failure(self) -> None:
        self.failures += 1
        if self.failures >= self.failure_threshold:
            self.state = CircuitState.OPEN
            self.opened_at = time.time()


class BookingClientMiddleware:
    def __init__(
        self,
        registry_host: str = REGISTRY_HOST,
        registry_port: int = REGISTRY_PORT,
        max_retries: int = 3,
        retry_backoff: float = 0.35,
    ) -> None:
        self.registry_url = f"http://{registry_host}:{registry_port}/RPC2"
        self.max_retries = max_retries
        self.retry_backoff = retry_backoff
        self.breakers: dict[str, CircuitBreaker] = {}

    def _discover_instances(self) -> list[dict]:
        with ServerProxy(self.registry_url, allow_none=True) as registry:
            result = registry.discover(BOOKING_SERVICE_NAME)
        if not result.get("ok"):
            return []
        return result.get("instances", [])

    def _pick_instance(self) -> dict | None:
        instances = self._discover_instances()
        random.shuffle(instances)
        for inst in instances:
            key = f"{inst['host']}:{inst['port']}"
            breaker = self.breakers.setdefault(key, CircuitBreaker())
            if breaker.before_request():
                return inst
        return None

    def _remote_call(self, method_name: str, *args):
        last_error = "Nenhuma instância disponível"
        for attempt in range(1, self.max_retries + 1):
            instance = self._pick_instance()
            if not instance:
                return {
                    "ok": False,
                    "error": "Serviço indisponível no momento (circuit breaker/registry)",
                    "code": "SERVICE_UNAVAILABLE",
                }

            endpoint = f"http://{instance['host']}:{instance['port']}/RPC2"
            key = f"{instance['host']}:{instance['port']}"
            breaker = self.breakers[key]

            try:
                with ServerProxy(endpoint, allow_none=True) as server:
                    method = getattr(server, method_name)
                    response = method(*args)
                breaker.on_success()
                return response
            except (ConnectionRefusedError, TimeoutError, OSError, Fault, ProtocolError) as exc:
                last_error = str(exc)
                breaker.on_failure()
                if attempt < self.max_retries:
                    time.sleep(self.retry_backoff * attempt)

        return {
            "ok": False,
            "error": f"Falha de comunicação após retries: {last_error}",
            "code": "RPC_ERROR",
        }

    def list_resources(self) -> dict:
        return self._remote_call("list_resources")

    def get_day_schedule(self, resource_id: int, date: str) -> dict:
        return self._remote_call("get_day_schedule", int(resource_id), date)

    def create_reservation(self, resource_id: int, date: str, slot: str, user_id: str) -> dict:
        return self._remote_call("create_reservation", int(resource_id), date, slot, user_id)
