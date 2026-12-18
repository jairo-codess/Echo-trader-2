from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from src.database import get_connection

EASTERN = ZoneInfo("America/New_York")

# These states describe the local submission guard, not broker order status.
_ALLOWED_SUBMISSION_STATES = {"REJECTED", "UNKNOWN", "SUBMITTED"}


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
        conn.execute("""
            CREATE TABLE IF NOT EXISTS paper_submission_guard (
                client_order_id TEXT PRIMARY KEY,
                symbol TEXT NOT NULL,
                side TEXT NOT NULL,
                quantity REAL NOT NULL,
                state TEXT NOT NULL,
                broker_order_id TEXT,
                error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.commit()


def reserve_paper_submission(client_order_id, symbol, side, quantity):
    """Atomically reserve an idempotency key before a paper broker call."""
    client_order_id = str(client_order_id or "").strip()
    symbol = str(symbol or "").strip().upper()
    side = str(side or "").strip().upper()

    try:
        quantity = float(quantity)
    except (TypeError, ValueError):
        return {"reserved": False, "reason": "Invalid submission quantity."}

    if (
        not client_order_id
        or not symbol
        or not symbol.isalnum()
        or side != "BUY"
        or quantity <= 0
    ):
        return {"reserved": False, "reason": "Invalid paper submission details."}

    initialize_paper_ledger()
    timestamp = datetime.now(timezone.utc).isoformat()

    try:
        with get_connection() as conn:
            # Serialize competing reservations so duplicate requests cannot
            # both pass the existence check.
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                "SELECT state FROM paper_submission_guard WHERE client_order_id = ?",
                (client_order_id,),
            ).fetchone()

            if existing is not None:
                return {
                    "reserved": False,
                    "duplicate": True,
                    "state": existing["state"],
                    "reason": (
                        "This submission ID has already been reserved. "
                        "Reconcile it before attempting anything else."
                    ),
                }

            conn.execute("""
                INSERT INTO paper_submission_guard
                (client_order_id, symbol, side, quantity, state,
                 created_at, updated_at)
                VALUES (?, ?, ?, ?, 'RESERVED', ?, ?)
            """, (
                client_order_id, symbol, side, quantity, timestamp, timestamp,
            ))
            conn.commit()

        return {
            "reserved": True,
            "duplicate": False,
            "state": "RESERVED",
            "client_order_id": client_order_id,
        }
    except Exception as exc:
        return {
            "reserved": False,
            "duplicate": False,
            "reason": f"Could not reserve paper submission: {exc}",
        }


def update_paper_submission(
    client_order_id,
    state,
    broker_order_id=None,
    error=None,
):
    """Move a reservation out of RESERVED exactly once; never reset it."""
    client_order_id = str(client_order_id or "").strip()
    state = str(state or "").strip().upper()

    if not client_order_id or state not in _ALLOWED_SUBMISSION_STATES:
        return {"updated": False, "error": "Invalid submission update."}

    initialize_paper_ledger()
    timestamp = datetime.now(timezone.utc).isoformat()

    try:
        with get_connection() as conn:
            cursor = conn.execute("""
                UPDATE paper_submission_guard
                SET state = ?,
                    broker_order_id = ?,
                    error = ?,
                    updated_at = ?
                WHERE client_order_id = ? AND state = 'RESERVED'
            """, (
                state,
                str(broker_order_id) if broker_order_id else None,
                str(error)[:1000] if error else None,
                timestamp,
                client_order_id,
            ))
            conn.commit()

            if cursor.rowcount == 1:
                return {
                    "updated": True,
                    "state": state,
                    "client_order_id": client_order_id,
                }

            existing = conn.execute(
                "SELECT state FROM paper_submission_guard WHERE client_order_id = ?",
                (client_order_id,),
            ).fetchone()

        if existing is None:
            return {"updated": False, "error": "Submission reservation not found."}

        return {
            "updated": False,
            "state": existing["state"],
            "error": "Submission is no longer in RESERVED state; no overwrite was made.",
        }
    except Exception as exc:
        return {"updated": False, "error": str(exc)}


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
