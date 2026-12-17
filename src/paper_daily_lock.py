
import math
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from src.database import get_connection


EASTERN = ZoneInfo("America/New_York")
MAX_DAILY_LOSS_PERCENT = 0.02


def _trading_date():
    return datetime.now(timezone.utc).astimezone(
        EASTERN
    ).date().isoformat()


def _ensure_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS paper_daily_locks (
            trading_date TEXT PRIMARY KEY,
            locked INTEGER NOT NULL,
            reason TEXT NOT NULL,
            locked_at TEXT NOT NULL
        )
    """)


def get_daily_lock_status():
    trading_date = _trading_date()

    try:
        with get_connection() as conn:
            _ensure_table(conn)

            row = conn.execute(
                """
                SELECT locked, reason, locked_at
                FROM paper_daily_locks
                WHERE trading_date = ?
                """,
                (trading_date,),
            ).fetchone()

        if row is None:
            return {
                "success": True,
                "locked": False,
                "trading_date": trading_date,
            }

        return {
            "success": True,
            "locked": bool(row[0]),
            "reason": row[1],
            "locked_at": row[2],
            "trading_date": trading_date,
        }

    except Exception as exc:
        return {
            "success": False,
            "locked": True,
            "reason": f"Lock status unavailable: {exc}",
            "trading_date": trading_date,
        }


def activate_daily_lock(reason):
    trading_date = _trading_date()
    locked_at = datetime.now(timezone.utc).isoformat()

    try:
        with get_connection() as conn:
            _ensure_table(conn)

            conn.execute(
                """
                INSERT INTO paper_daily_locks
                (trading_date, locked, reason, locked_at)
                VALUES (?, 1, ?, ?)
                ON CONFLICT(trading_date)
                DO UPDATE SET
                    locked = 1,
                    reason = excluded.reason,
                    locked_at = excluded.locked_at
                """,
                (
                    trading_date,
                    str(reason),
                    locked_at,
                ),
            )

        return {
            "success": True,
            "approved": False,
            "locked": True,
            "reason": str(reason),
            "locked_at": locked_at,
            "trading_date": trading_date,
            "paper_only": True,
            "live_execution": False,
        }

    except Exception as exc:
        return {
            "success": False,
            "approved": False,
            "locked": True,
            "reason": f"Could not save daily lock: {exc}",
            "trading_date": trading_date,
            "paper_only": True,
            "live_execution": False,
        }


def enforce_daily_loss_lock(
    starting_equity,
    current_equity,
):
    try:
        if (
            isinstance(starting_equity, bool)
            or isinstance(current_equity, bool)
        ):
            raise ValueError("Boolean equity values are invalid.")

        starting = float(starting_equity)
        current = float(current_equity)

        if (
            not math.isfinite(starting)
            or not math.isfinite(current)
            or starting <= 0
            or current < 0
        ):
            raise ValueError("Invalid equity values.")

        existing = get_daily_lock_status()

        if not isinstance(existing, dict):
            raise ValueError("Invalid daily lock response.")

        if existing.get("success") is False:
            return {
                **existing,
                "approved": False,
                "locked": True,
                "paper_only": True,
                "live_execution": False,
            }

        if existing.get("locked") is True:
            return {
                **existing,
                "approved": False,
                "paper_only": True,
                "live_execution": False,
            }

        loss_percent = max(
            0.0,
            (starting - current) / starting,
        )

        if loss_percent >= MAX_DAILY_LOSS_PERCENT:
            return activate_daily_lock(
                "Daily loss limit reached: "
                f"{loss_percent:.2%}"
            )

        return {
            "success": True,
            "approved": True,
            "locked": False,
            "loss_percent": loss_percent,
            "trading_date": _trading_date(),
            "paper_only": True,
            "live_execution": False,
        }

    except Exception as exc:
        return {
            "success": False,
            "approved": False,
            "locked": True,
            "reason": f"Daily loss check failed: {exc}",
            "paper_only": True,
            "live_execution": False,
        }
