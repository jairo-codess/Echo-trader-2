
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from src.database import get_connection

EASTERN = ZoneInfo("America/New_York")


def initialize_paper_ledger():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS paper_order_ledger (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id TEXT NOT NULL UNIQUE,
                symbol TEXT NOT NULL,
                side TEXT NOT NULL,
                quantity REAL NOT NULL,
                status TEXT NOT NULL,
                timestamp TEXT NOT NULL
            )
        """)
        conn.commit()


def record_paper_order(order):
    if not isinstance(order, dict):
        return {"saved": False, "error": "Invalid order data."}

    if order.get("success") is not True:
        return {"saved": False, "error": "Order was not successful."}

    if order.get("paper_only") is not True:
        return {"saved": False, "error": "Paper-only verification failed."}

    order_id = str(order.get("order_id", "")).strip()
    symbol = str(order.get("symbol", "")).strip().upper()
    side = str(order.get("side", "BUY")).upper()

    try:
        quantity = float(order.get("quantity"))
        if quantity <= 0:
            raise ValueError()
    except (TypeError, ValueError):
        return {"saved": False, "error": "Invalid quantity."}

    if not order_id or not symbol or side != "BUY":
        return {"saved": False, "error": "Invalid order details."}

    initialize_paper_ledger()

    try:
        with get_connection() as conn:
            conn.execute("""
                INSERT INTO paper_order_ledger
                (order_id, symbol, side, quantity, status, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                order_id,
                symbol,
                side,
                quantity,
                str(order.get("order_status", "SUBMITTED")),
                datetime.now(timezone.utc).isoformat(),
            ))
            conn.commit()

        return {"saved": True, "order_id": order_id}

    except Exception as exc:
        return {"saved": False, "error": str(exc)}


def get_paper_trades_today():
    initialize_paper_ledger()

    today = datetime.now(EASTERN).date().isoformat()

    with get_connection() as conn:
        row = conn.execute("""
            SELECT COUNT(*)
            FROM paper_order_ledger
            WHERE timestamp LIKE ?
        """, (today + "%",)).fetchone()

    return int(row[0]) if row else 0


def get_paper_ledger_history(limit=50):
    initialize_paper_ledger()

    limit = max(1, min(int(limit), 500))

    with get_connection() as conn:
        rows = conn.execute("""
            SELECT order_id, symbol, side, quantity, status, timestamp
            FROM paper_order_ledger
            ORDER BY id DESC
            LIMIT ?
        """, (limit,)).fetchall()

    return [
        {
            "order_id": row[0],
            "symbol": row[1],
            "side": row[2],
            "quantity": row[3],
            "status": row[4],
            "timestamp": row[5],
        }
        for row in rows
    ]
