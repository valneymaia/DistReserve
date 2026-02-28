import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from common.config import DB_PATH


def main() -> None:
    db_file = Path(DB_PATH)
    if not db_file.exists():
        print(f"Banco não encontrado em: {db_file}")
        print("Nada para limpar.")
        return

    conn = sqlite3.connect(str(db_file))
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM reservations")
        before_count = cursor.fetchone()[0]

        cursor.execute("DELETE FROM reservations")
        conn.commit()

        cursor.execute("VACUUM")
        cursor.execute("SELECT COUNT(*) FROM reservations")
        after_count = cursor.fetchone()[0]

        print("=== DistReserve | Reset da Agenda ===")
        print(f"Registros antes: {before_count}")
        print(f"Registros depois: {after_count}")
        print("Agendamentos limpos com sucesso.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
