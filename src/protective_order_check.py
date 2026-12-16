
# src/protective_order_check.py
# Commit: Add broker protective stop verification

import math

from alpaca.trading.client import TradingClient
from alpaca.trading.requests import GetOrdersRequest
from alpaca.trading.enums import QueryOrderStatus

from src.config import ALPACA_API_KEY, ALPACA_SECRET_KEY


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _number(value):
    try:
        if value is None or isinstance(value, bool):
            return None
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def _normalize(value):
    return str(value or "").lower().split(".")[-1]


def _flatten_orders(orders):
    flattened = []

    for order in orders or []:
        flattened.append(order)
        legs = _get(order, "legs", []) or []
        flattened.extend(_flatten_orders(legs))

    return flattened


def verify_protective_stops(positions, orders):
    positions = positions or []
    orders = _flatten_orders(orders)

    results = []

    for position in positions:
        symbol = str(_get(position, "symbol", "")).upper()
        side = _normalize(_get(position, "side"))
        position_qty = _number(_get(position, "qty"))

        required_side = "sell" if side == "long" else "buy"

        if not symbol or position_qty is None or position_qty == 0:
            results.append({
                "symbol": symbol or "UNKNOWN",
                "verified": False,
                "reason": "Position information is incomplete.",
            })
            continue

        protected_qty = 0.0

        for order in orders:
            order_symbol = str(_get(order, "symbol", "")).upper()
            order_side = _normalize(_get(order, "side"))
            order_type = _normalize(_get(order, "type"))
            order_qty = _number(_get(order, "qty"))
            stop_price = _number(_get(order, "stop_price"))

            is_stop = order_type in ("stop", "stop_limit")

            if (
                order_symbol == symbol
                and order_side == required_side
                and is_stop
                and order_qty is not None
                and order_qty > 0
                and stop_price is not None
                and stop_price > 0
            ):
                protected_qty += order_qty

        verified = protected_qty >= abs(position_qty)

        results.append({
            "symbol": symbol,
            "position_quantity": abs(position_qty),
            "protected_quantity": protected_qty,
            "verified": verified,
            "reason": (
                "Open protective stop quantity covers the position."
                if verified
                else "No sufficient matching protective stop was found."
            ),
        })

    all_verified = all(item["verified"] for item in results)

    return {
        "approved": all_verified,
        "status": (
            "NO OPEN POSITIONS"
            if not results
            else "VERIFIED" if all_verified else "PROTECTION INCOMPLETE"
        ),
        "positions_checked": len(results),
        "positions_protected": sum(
            1 for item in results if item["verified"]
        ),
        "results": results,
        "read_only": True,
        "order_execution": False,
    }


def get_protective_stop_report():
    if not ALPACA_API_KEY or not ALPACA_SECRET_KEY:
        return {
            "approved": False,
            "status": "CREDENTIALS MISSING",
            "results": [],
            "read_only": True,
            "order_execution": False,
        }

    try:
        client = TradingClient(
            ALPACA_API_KEY,
            ALPACA_SECRET_KEY,
            paper=True,
        )

        positions = client.get_all_positions()

        request = GetOrdersRequest(
            status=QueryOrderStatus.OPEN,
            nested=True,
        )

        orders = client.get_orders(filter=request)

        return verify_protective_stops(positions, orders)

    except Exception as exc:
        return {
            "approved": False,
            "status": "VERIFICATION ERROR",
            "error": str(exc),
            "results": [],
            "read_only": True,
            "order_execution": False,
        }
