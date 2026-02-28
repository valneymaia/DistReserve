import argparse
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from common.config import DB_PATH


def _to_local_display(iso_value: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_value)
        if dt.tzinfo is None:
            return dt.strftime("%d/%m/%Y %H:%M:%S")
        return dt.astimezone().strftime("%d/%m/%Y %H:%M:%S %z")
    except Exception:
        return iso_value


def _fetch_rows(conn: sqlite3.Connection, limit: int) -> list[sqlite3.Row]:
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    has_conflict_events = cur.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='conflict_events'"
    ).fetchone() is not None
    has_reservation_audit = cur.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='reservation_audit'"
    ).fetchone() is not None

    rows: list[sqlite3.Row] = []

    if has_conflict_events:
        rows.extend(
            cur.execute(
                """
                SELECT
                    created_at,
                    resource_id,
                    date,
                    slot,
                    user_id,
                    reason,
                    server_instance,
                    lamport_ts
                FROM conflict_events
                ORDER BY datetime(created_at) DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        )

    if has_reservation_audit:
        rows.extend(
            cur.execute(
                """
                SELECT
                    created_at,
                    resource_id,
                    date,
                    slot,
                    user_id,
                    COALESCE(reason, 'Conflito') AS reason,
                    server_instance,
                    lamport_ts
                FROM reservation_audit
                WHERE outcome = 'CONFLICT'
                ORDER BY datetime(created_at) DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        )

    unique: dict[tuple, sqlite3.Row] = {}
    for row in rows:
        key = (
            row["created_at"],
            row["resource_id"],
            row["date"],
            row["slot"],
            row["user_id"],
            row["reason"],
            row["server_instance"],
            row["lamport_ts"],
        )
        unique[key] = row

    result = sorted(unique.values(), key=lambda r: r["created_at"], reverse=True)
    return result[:limit]


def _count_totals(conn: sqlite3.Connection) -> tuple[int, dict[str, int]]:
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    rows: list[sqlite3.Row] = []

    has_conflict_events = cur.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='conflict_events'"
    ).fetchone() is not None
    has_reservation_audit = cur.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='reservation_audit'"
    ).fetchone() is not None

    if has_conflict_events:
        rows.extend(
            cur.execute(
                """
                SELECT created_at, resource_id, date, slot, user_id, reason,
                       server_instance, lamport_ts
                FROM conflict_events
                """
            ).fetchall()
        )

    if has_reservation_audit:
        rows.extend(
            cur.execute(
                """
                SELECT created_at, resource_id, date, slot, user_id,
                       COALESCE(reason, 'Conflito') AS reason,
                       server_instance, lamport_ts
                FROM reservation_audit
                WHERE outcome = 'CONFLICT'
                """
            ).fetchall()
        )

    unique_keys = set()
    by_server: dict[str, int] = {}

    for row in rows:
        key = (
            row["created_at"],
            row["resource_id"],
            row["date"],
            row["slot"],
            row["user_id"],
            row["reason"],
            row["server_instance"],
            row["lamport_ts"],
        )
        if key in unique_keys:
            continue
        unique_keys.add(key)
        server_name = row["server_instance"] or "desconhecido"
        by_server[server_name] = by_server.get(server_name, 0) + 1

    return len(unique_keys), by_server


def main() -> None:
    parser = argparse.ArgumentParser(description="Mostra conflitos de reserva registrados")
    parser.add_argument("-limit", "--limit", type=int, default=15, help="Quantidade de linhas no log")
    args = parser.parse_args()

    db_file = Path(DB_PATH)
    if not db_file.exists():
        print("=== DistReserve | Log de Conflitos ===")
        print(f"Banco não encontrado: {db_file}")
        return

    with sqlite3.connect(str(db_file)) as conn:
        total_conflicts, by_server = _count_totals(conn)
        rows = _fetch_rows(conn, max(1, args.limit))

    print("=== DistReserve | Log de Conflitos ===")
    print(f"Total de conflitos: {total_conflicts}")
    if by_server:
        ordered = sorted(by_server.items(), key=lambda item: item[0])
        summary = ", ".join(f"{name}={count}" for name, count in ordered)
        print(f"Por servidor: {summary}")
    if not rows:
        print("Nenhum conflito registrado.")
        return

    for idx, row in enumerate(rows, start=1):
        created_at_display = _to_local_display(row["created_at"])
        print(
            f"[{idx}] {created_at_display} | recurso={row['resource_id']} | "
            f"{row['date']} {row['slot']} | user={row['user_id']} | "
            f"motivo={row['reason']} | servidor={row['server_instance']} | "
            f"lamport={row['lamport_ts']}"
        )


if __name__ == "__main__":
    main()
