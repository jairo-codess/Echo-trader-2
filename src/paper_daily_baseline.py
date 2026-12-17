
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from src.database import get_connection


EASTERN = ZoneInfo("America/New_York")


def get_or_create_daily_baseline(current_equity):
    try:
        equity = float(current_equity)

        if equity <= 0:
            raise ValueError("Equity must be positive.")

        now = datetime.now(timezone.utc)
        trading_date = now.astimezone(EASTERN).date().isoformat()

        with get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS paper_daily_baselines (
                    trading_date TEXT PRIMARY KEY,
                    starting_equity REAL NOT NULL,
                    captured_at TEXT NOT NULL
                )
            """)

            existing = conn.execute(
                """
                SELECT starting_equity, captured_at
                FROM paper_daily_baselines
                WHERE trading_date = ?
                """,
                (trading_date,),
            ).fetchone()

            if existing:
                return {
                    "success": True,
                    "trading_date": trading_date,
                    "starting_equity": float(existing[0]),
                    "captured_at": existing[1],
                    "created_today": False,
                }

            captured_at = now.isoformat()

            conn.execute(
                """
                INSERT INTO paper_daily_baselines
                (trading_date, starting_equity, captured_at)
                VALUES (?, ?, ?)
                """,
                (trading_date, equity, captured_at),
            )

            return {
                "success": True,
                "trading_date": trading_date,
                "starting_equity": equity,
                "captured_at": captured_at,
                "created_today": True,
            }

    except Exception as exc:
        return {
            "success": False,
            "error": str(exc),
        }
