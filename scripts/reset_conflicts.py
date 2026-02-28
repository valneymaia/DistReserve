import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from common.config import DB_PATH


def _count(cur: sqlite3.Cursor, table: str, where: str = "") -> int:
    sql = f"SELECT COUNT(*) FROM {table}"
    if where:
        sql += f" WHERE {where}"
    return int(cur.execute(sql).fetchone()[0])


def main() -> None:
    db_file = Path(DB_PATH)
    if not db_file.exists():
        print(f"Banco não encontrado em: {db_file}")
        return

    with sqlite3.connect(str(db_file), timeout=20) as conn:
        cur = conn.cursor()

        has_conflict_events = cur.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='conflict_events'"
        ).fetchone() is not None
        has_reservation_audit = cur.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='reservation_audit'"
        ).fetchone() is not None

        before_conflict_events = _count(cur, "conflict_events") if has_conflict_events else 0
        before_conflict_audit = _count(cur, "reservation_audit", "outcome='CONFLICT'") if has_reservation_audit else 0

        if has_conflict_events:
            cur.execute("DELETE FROM conflict_events")

        if has_reservation_audit:
            cur.execute("DELETE FROM reservation_audit WHERE outcome='CONFLICT'")

        conn.commit()

        after_conflict_events = _count(cur, "conflict_events") if has_conflict_events else 0
        after_conflict_audit = _count(cur, "reservation_audit", "outcome='CONFLICT'") if has_reservation_audit else 0

    print("=== DistReserve | Reset de Conflitos ===")
    print(f"conflict_events: {before_conflict_events} -> {after_conflict_events}")
    print(f"reservation_audit (CONFLICT): {before_conflict_audit} -> {after_conflict_audit}")
    print("Log de conflitos limpo com sucesso.")


if __name__ == "__main__":
    main()
