from datetime import datetime, timezone

from common.lamport import LamportClock
from common.time_slots import generate_slots
from server.db import Database


class BookingService:
    def __init__(self, db: Database | None = None, server_instance: str = "primary") -> None:
        self.db = db or Database()
        self.clock = LamportClock()
        self.server_instance = server_instance

    def _log_audit(
        self,
        conn,
        resource_id: int,
        date: str,
        slot: str,
        user_id: str,
        outcome: str,
        reason: str,
        lamport_ts: int,
        created_at: str,
    ) -> None:
        try:
            conn.execute(
                """
                INSERT INTO reservation_audit(resource_id, date, slot, user_id, outcome, reason, server_instance, lamport_ts, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (resource_id, date, slot, user_id, outcome, reason, self.server_instance, lamport_ts, created_at),
            )
            if outcome == "CONFLICT":
                conn.execute(
                    """
                    INSERT INTO conflict_events(resource_id, date, slot, user_id, reason, server_instance, lamport_ts, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (resource_id, date, slot, user_id, reason, self.server_instance, lamport_ts, created_at),
                )
        except Exception:
            pass

    def ping(self) -> dict:
        return {"ok": True, "message": "booking service online", "lamport": self.clock.tick()}

    def list_resources(self) -> dict:
        with self.db.connection() as conn:
            rows = conn.execute("SELECT id, name, capacity FROM resources ORDER BY id").fetchall()
        return {
            "ok": True,
            "resources": [dict(row) for row in rows],
            "lamport": self.clock.tick(),
        }

    def get_day_schedule(self, resource_id: int, date: str) -> dict:
        slots = generate_slots()
        with self.db.connection() as conn:
            resource = conn.execute(
                "SELECT id, name, capacity FROM resources WHERE id = ?", (int(resource_id),)
            ).fetchone()
            if not resource:
                return {"ok": False, "error": "Recurso não encontrado", "lamport": self.clock.tick()}

            rows = conn.execute(
                """
                SELECT slot, COUNT(*) AS booked, GROUP_CONCAT(user_id, ', ') AS users
                FROM reservations
                WHERE resource_id = ? AND date = ? AND status = 'CONFIRMED'
                GROUP BY slot
                """,
                (int(resource_id), date),
            ).fetchall()

        booked_by_slot = {row["slot"]: int(row["booked"]) for row in rows}
        users_by_slot = {
            row["slot"]: [user.strip() for user in (row["users"] or "").split(",") if user.strip()]
            for row in rows
        }
        capacity = int(resource["capacity"])
        schedule = []
        for slot in slots:
            booked = booked_by_slot.get(slot, 0)
            available = max(capacity - booked, 0)
            users = users_by_slot.get(slot, [])
            schedule.append(
                {
                    "slot": slot,
                    "capacity": capacity,
                    "booked": booked,
                    "available": available,
                    "is_available": available > 0,
                    "users": users,
                }
            )

        return {
            "ok": True,
            "resource": dict(resource),
            "date": date,
            "schedule": schedule,
            "lamport": self.clock.tick(),
        }

    def create_reservation(self, resource_id: int, date: str, slot: str, user_id: str) -> dict:
        user_id = (user_id or "").strip()
        if not user_id:
            return {"ok": False, "error": "user_id é obrigatório", "code": "VALIDATION"}

        now = datetime.now(timezone.utc).isoformat()
        resource_id = int(resource_id)
        lamport_value = self.clock.tick()

        with self.db.connection() as conn:
            resource = conn.execute(
                "SELECT id, name, capacity FROM resources WHERE id = ?", (resource_id,)
            ).fetchone()
            if not resource:
                return {"ok": False, "error": "Recurso não encontrado", "code": "NOT_FOUND", "lamport": lamport_value}

            try:
                conn.execute("BEGIN IMMEDIATE")
                booked_count = conn.execute(
                    """
                    SELECT COUNT(*) AS total
                    FROM reservations
                    WHERE resource_id = ? AND date = ? AND slot = ? AND status = 'CONFIRMED'
                    """,
                    (resource_id, date, slot),
                ).fetchone()["total"]
                capacity = int(resource["capacity"])
                if booked_count >= capacity:
                    conn.execute("ROLLBACK")
                    self._log_audit(
                        conn,
                        resource_id,
                        date,
                        slot,
                        user_id,
                        "CONFLICT",
                        "Horário indisponível",
                        lamport_value,
                        now,
                    )
                    return {
                        "ok": False,
                        "error": "Horário indisponível",
                        "code": "CONFLICT",
                        "lamport": lamport_value,
                    }

                conn.execute(
                    """
                    INSERT INTO reservations(resource_id, date, slot, user_id, status, lamport_ts, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 'CONFIRMED', ?, ?, ?)
                    """,
                    (resource_id, date, slot, user_id, lamport_value, now, now),
                )
                conn.execute("COMMIT")
                self._log_audit(
                    conn,
                    resource_id,
                    date,
                    slot,
                    user_id,
                    "SUCCESS",
                    "Reserva confirmada",
                    lamport_value,
                    now,
                )
                return {
                    "ok": True,
                    "message": "Reserva confirmada",
                    "code": "SUCCESS",
                    "lamport": lamport_value,
                }
            except Exception as exc:
                conn.execute("ROLLBACK")
                if "UNIQUE constraint failed" in str(exc):
                    self._log_audit(
                        conn,
                        resource_id,
                        date,
                        slot,
                        user_id,
                        "CONFLICT",
                        "Usuário já possui reserva neste horário",
                        lamport_value,
                        now,
                    )
                    return {
                        "ok": False,
                        "error": "Usuário já possui reserva neste horário",
                        "code": "CONFLICT",
                        "lamport": lamport_value,
                    }
                self._log_audit(
                    conn,
                    resource_id,
                    date,
                    slot,
                    user_id,
                    "ERROR",
                    f"Falha ao reservar: {exc}",
                    lamport_value,
                    now,
                )
                return {
                    "ok": False,
                    "error": f"Falha ao reservar: {exc}",
                    "code": "SERVER_ERROR",
                    "lamport": lamport_value,
                }
