
from datetime import datetime, timezone

from src.paper_executor import get_paper_client
from src.paper_trade_ledger import get_paper_ledger_history


def reconcile_paper_orders(limit=100):
    """
    Read-only comparison of ECHO ledger records
    against Alpaca paper broker orders.
    Never submits or modifies orders.
    """

    try:
        client = get_paper_client()

        broker_orders = client.get_orders()

        broker_by_id = {
            str(order.id): order
            for order in broker_orders
        }

        ledger_records = get_paper_ledger_history(limit=limit)

        ledger_by_id = {
            str(record.get("order_id")): record
            for record in ledger_records
            if record.get("order_id")
        }

        missing_from_ledger = []
        missing_from_broker = []
        status_mismatches = []

        for order_id, order in broker_by_id.items():
            ledger = ledger_by_id.get(order_id)

            if ledger is None:
                missing_from_ledger.append({
                    "order_id": order_id,
                    "symbol": str(order.symbol),
                    "status": str(order.status),
                })
                continue

            broker_status = str(order.status).lower()
            ledger_status = str(
                ledger.get("status", "")
            ).lower()

            if broker_status != ledger_status:
                status_mismatches.append({
                    "order_id": order_id,
                    "symbol": str(order.symbol),
                    "broker_status": broker_status,
                    "ledger_status": ledger_status,
                })

        for order_id, ledger in ledger_by_id.items():
            if order_id not in broker_by_id:
                missing_from_broker.append({
                    "order_id": order_id,
                    "symbol": ledger.get("symbol"),
                    "ledger_status": ledger.get("status"),
                })

        return {
            "success": True,
            "paper_only": True,
            "checked_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "broker_orders_checked": len(broker_by_id),
            "ledger_orders_checked": len(ledger_by_id),
            "missing_from_ledger": missing_from_ledger,
            "missing_from_broker": missing_from_broker,
            "status_mismatches": status_mismatches,
            "reconciled": (
                not missing_from_ledger
                and not missing_from_broker
                and not status_mismatches
            ),
        }

    except Exception as exc:
        return {
            "success": False,
            "paper_only": True,
            "error": str(exc),
        }
