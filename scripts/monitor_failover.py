import argparse
import sys
import time
from pathlib import Path
from xmlrpc.client import ServerProxy

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from client.middleware import BookingClientMiddleware
from common.config import BOOKING_SERVICE_NAME, REGISTRY_HOST, REGISTRY_PORT

PRIMARY_PORT = 9100
BACKUP_PORT = 9101


def discover_instances() -> list[dict]:
    registry_url = f"http://{REGISTRY_HOST}:{REGISTRY_PORT}/RPC2"
    with ServerProxy(registry_url, allow_none=True) as registry:
        resp = registry.discover(BOOKING_SERVICE_NAME)
    if not resp.get("ok"):
        return []
    return resp.get("instances", [])


def classify(instances: list[dict]) -> tuple[bool, bool]:
    ports = {int(inst.get("port", -1)) for inst in instances}
    return (PRIMARY_PORT in ports, BACKUP_PORT in ports)


def middleware_alive(middleware: BookingClientMiddleware) -> bool:
    response = middleware.list_resources()
    return bool(response.get("ok"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Monitora failover do DistReserve")
    parser.add_argument("--timeout", type=int, default=90, help="Tempo máximo de monitoramento (segundos)")
    parser.add_argument("--interval", type=float, default=1.5, help="Intervalo entre verificações")
    args = parser.parse_args()

    middleware = BookingClientMiddleware()

    print("=== DistReserve | Monitor de Failover ===")
    print("Esperado: primário (9100) cair e backup (9101) manter atendimento.")

    start = time.time()
    seen_primary_up = False

    while (time.time() - start) <= args.timeout:
        try:
            instances = discover_instances()
        except Exception as exc:
            print(f"[WARN] Falha ao consultar registry: {exc}")
            instances = []

        primary_up, backup_up = classify(instances)
        client_ok = middleware_alive(middleware)

        print(
            f"[status] primary={primary_up} backup={backup_up} "
            f"client_ok={client_ok} instances={len(instances)}"
        )

        if primary_up:
            seen_primary_up = True

        if seen_primary_up and (not primary_up) and backup_up and client_ok:
            print("[OK] Failover detectado: primário caiu e backup assumiu com sucesso.")
            return 0

        time.sleep(args.interval)

    print("[ERRO] Failover não detectado dentro do tempo limite.")
    print("Dica: suba os dois servidores e derrube o primário durante o monitoramento.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
