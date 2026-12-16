
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from src.config import DATABASE_PATH


def now_utc():
    return datetime.now(timezone.utc).isoformat()


def today_et():
    return datetime.now(ZoneInfo("America/New_York")).date().isoformat()


def get_connection():
    path = Path(DATABASE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path, timeout=20)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


def initialize_database():
    with get_connection() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS trade_decisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                symbol TEXT NOT NULL,
                decision TEXT NOT NULL,
                confidence REAL,
                explanation TEXT
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS system_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                level TEXT NOT NULL,
                message TEXT NOT NULL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS account_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                equity REAL NOT NULL,
                buying_power REAL NOT NULL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS risk_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                trading_date TEXT NOT NULL,
                daily_start_equity REAL NOT NULL,
                high_water_mark REAL NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS risk_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                level TEXT NOT NULL,
                event_type TEXT NOT NULL,
                message TEXT NOT NULL,
                equity REAL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS trade_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                symbol TEXT NOT NULL,
                side TEXT NOT NULL,
                quantity REAL NOT NULL,
                entry_price REAL NOT NULL,
                exit_price REAL,
                status TEXT NOT NULL,
                realized_pnl REAL
            )
        """)


def log_event(message, level="INFO"):
    with get_connection() as db:
        db.execute(
            """
            INSERT INTO system_events (timestamp, level, message)
            VALUES (?, ?, ?)
            """,
            (now_utc(), level, str(message))
        )


def log_decision(symbol, decision, confidence=None, explanation=""):
    with get_connection() as db:
        db.execute(
            """
            INSERT INTO trade_decisions
            (timestamp, symbol, decision, confidence, explanation)
            VALUES (?, ?, ?, ?, ?)
            """,
            (now_utc(), symbol, decision, confidence, explanation)
        )


def record_account_snapshot(equity, buying_power):
    equity = float(equity)
    buying_power = float(buying_power)

    if equity <= 0 or buying_power < 0:
        raise ValueError("Invalid account snapshot.")

    timestamp = now_utc()
    trading_date = today_et()

    with get_connection() as db:
        state = db.execute(
            "SELECT * FROM risk_state WHERE id = 1"
        ).fetchone()

        if state is None:
            db.execute(
                """
                INSERT INTO risk_state
                (id, trading_date, daily_start_equity,
                 high_water_mark, updated_at)
                VALUES (1, ?, ?, ?, ?)
                """,
                (trading_date, equity, equity, timestamp)
            )
        else:
            daily_start = state["daily_start_equity"]
            high_water = state["high_water_mark"]

            if state["trading_date"] != trading_date:
                daily_start = equity

            high_water = max(high_water, equity)

            db.execute(
                """
                UPDATE risk_state
                SET trading_date = ?,
                    daily_start_equity = ?,
                    high_water_mark = ?,
                    updated_at = ?
                WHERE id = 1
                """,
                (trading_date, daily_start, high_water, timestamp)
            )

        db.execute(
            """
            INSERT INTO account_snapshots
            (timestamp, equity, buying_power)
            VALUES (?, ?, ?)
            """,
            (timestamp, equity, buying_power)
        )


def get_risk_state():
    with get_connection() as db:
        row = db.execute(
            "SELECT * FROM risk_state WHERE id = 1"
        ).fetchone()

    return dict(row) if row else None


def log_risk_event(event_type, message, equity=None, level="WARNING"):
    with get_connection() as db:
        db.execute(
            """
            INSERT INTO risk_events
            (timestamp, level, event_type, message, equity)
            VALUES (?, ?, ?, ?, ?)
            """,
            (now_utc(), level, event_type, str(message), equity)
        )


def get_recent_events(limit=20):
    with get_connection() as db:
        rows = db.execute(
            """
            SELECT timestamp, level, message
            FROM system_events
            ORDER BY id DESC LIMIT ?
            """,
            (int(limit),)
        ).fetchall()

    return [dict(row) for row in rows]

def get_recent_risk_events(limit=30):
    limit = max(1, min(int(limit), 200))

    with get_connection() as db:
        rows = db.execute(
            """
            SELECT id, timestamp, level, event_type, message, equity
            FROM risk_events
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        ).fetchall()

    return [dict(row) for row in rows]


def get_risk_event_count():
    with get_connection() as db:
        row = db.execute(
            "SELECT COUNT(*) AS total FROM risk_events"
        ).fetchone()

    return int(row["total"]) if row else 0


def clear_old_risk_events(days=90):
    days = max(1, min(int(days), 3650))

    with get_connection() as db:
        cursor = db.execute(
            """
            DELETE FROM risk_events
            WHERE timestamp < datetime('now', ?)
            """,
            (f"-{days} days",)
        )

    return cursor.rowcount
