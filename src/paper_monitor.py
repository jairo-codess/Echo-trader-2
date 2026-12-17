
from datetime import datetime, timezone

from src.paper_executor import get_paper_client


def get_paper_account_status():
    try:
        client = get_paper_client()
        account = client.get_account()

        return {
            "success": True,
            "equity": float(account.equity),
            "buying_power": float(account.buying_power),
            "cash": float(account.cash),
            "account_status": str(account.status),
            "paper_only": True,
        }

    except Exception as exc:
        return {
            "success": False,
            "error": str(exc),
            "paper_only": True,
        }


def get_paper_positions():
    try:
        client = get_paper_client()
        positions = client.get_all_positions()

        output = []

        for position in positions:
            output.append({
                "symbol": position.symbol,
                "quantity": float(position.qty),
                "side": str(position.side),
                "entry_price": float(position.avg_entry_price),
                "current_price": float(position.current_price),
                "market_value": float(position.market_value),
                "unrealized_pnl": float(position.unrealized_pl),
                "unrealized_pnl_percent": float(
                    position.unrealized_plpc
                ) * 100,
            })

        return {
            "success": True,
            "count": len(output),
            "positions": output,
            "paper_only": True,
        }

    except Exception as exc:
        return {
            "success": False,
            "error": str(exc),
            "positions": [],
            "paper_only": True,
        }


def get_paper_order_history(limit=50):
    try:
        limit = int(limit)

        if limit < 1 or limit > 500:
            raise ValueError("Limit must be between 1 and 500.")

        client = get_paper_client()
        orders = client.get_orders()

        output = []

        for order in orders[:limit]:
            output.append({
                "order_id": str(order.id),
                "symbol": order.symbol,
                "side": str(order.side),
                "quantity": float(order.qty or 0),
                "filled_quantity": float(
                    order.filled_qty or 0
                ),
                "status": str(order.status),
                "submitted_at": (
                    order.submitted_at.isoformat()
                    if order.submitted_at else None
                ),
                "filled_at": (
                    order.filled_at.isoformat()
                    if order.filled_at else None
                ),
            })

        return {
            "success": True,
            "count": len(output),
            "orders": output,
            "checked_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "paper_only": True,
        }

    except Exception as exc:
        return {
            "success": False,
            "error": str(exc),
            "orders": [],
            "paper_only": True,
        }


def get_paper_monitoring_report():
    account = get_paper_account_status()
    positions = get_paper_positions()
    orders = get_paper_order_history()

    return {
        "success": (
            account.get("success") is True
            and positions.get("success") is True
            and orders.get("success") is True
        ),
        "account": account,
        "positions": positions,
        "orders": orders,
        "paper_only": True,
        "live_execution": False,
    }
