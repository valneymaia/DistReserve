import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from common.config import DB_PATH


class Database:
    def __init__(self, db_path: str | Path = DB_PATH) -> None:
        self.db_path = str(db_path)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._migrate()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30, isolation_level=None, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    @contextmanager
    def connection(self):
        conn = self._connect()
        try:
            yield conn
        finally:
            conn.close()

    def _migrate(self) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self.connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS resources (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    capacity INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS reservations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    resource_id INTEGER NOT NULL,
                    date TEXT NOT NULL,
                    slot TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'CONFIRMED',
                    lamport_ts INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(resource_id) REFERENCES resources(id)
                );

                CREATE TABLE IF NOT EXISTS reservation_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    resource_id INTEGER NOT NULL,
                    date TEXT NOT NULL,
                    slot TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    reason TEXT,
                    server_instance TEXT NOT NULL,
                    lamport_ts INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS conflict_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    resource_id INTEGER NOT NULL,
                    date TEXT NOT NULL,
                    slot TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    server_instance TEXT NOT NULL,
                    lamport_ts INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(resource_id) REFERENCES resources(id)
                );

                CREATE UNIQUE INDEX IF NOT EXISTS idx_reservation_unique_user_slot
                    ON reservations(resource_id, date, slot, user_id)
                    WHERE status = 'CONFIRMED';

                CREATE INDEX IF NOT EXISTS idx_reservation_lookup
                    ON reservations(resource_id, date, slot, status);

                CREATE INDEX IF NOT EXISTS idx_reservation_audit_created
                    ON reservation_audit(created_at DESC);

                CREATE INDEX IF NOT EXISTS idx_conflict_events_created
                    ON conflict_events(created_at DESC);
                """
            )

            resource_count = conn.execute("SELECT COUNT(*) AS total FROM resources").fetchone()["total"]
            if resource_count == 0:
                conn.execute(
                    """
                    INSERT INTO resources(name, capacity, created_at, updated_at)
                    VALUES (?, ?, ?, ?), (?, ?, ?, ?)
                    """,
                    (
                        "Consultório 1", 1, now, now,
                        "Sala de Procedimentos", 2, now, now,
                    ),
                )
