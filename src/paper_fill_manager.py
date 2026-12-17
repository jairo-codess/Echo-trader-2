
import math

from src.paper_executor import get_paper_client


STOP_PERCENT = 0.01
TARGET_PERCENT = 0.02
PRICE_TOLERANCE = 0.01


def _number(value):
    if isinstance(value, bool):
        return None

    try:
        result = float(value)

        if math.isfinite(result) and result > 0:
            return result

    except (TypeError, ValueError):
        pass

    return None


def _normalize(value):
    return str(value or "").lower().split(".")[-1]


def _get_order_legs(order):
    return list(getattr(order, "legs", None) or [])


def _failure(status, reason, **extra):
    return {
        "approved": False,
        "protection_verified": False,
        "status": status,
        "reason": reason,
        "paper_only": True,
        "live_execution": False,
        "automatic_order_changes": False,
        **extra,
    }


def inspect_filled_paper_order(order_id):
    """
    Read-only inspection of a paper order.

    Checks the broker-reported fill price against
    existing protective bracket prices.

    Never submits or modifies orders.
    """

    if not order_id:
        return _failure(
            "BLOCKED",
            "Missing order ID.",
        )

    try:
        client = get_paper_client()
        order = client.get_order_by_id(str(order_id))

        status = _normalize(
            getattr(order, "status", "")
        )

        if status != "filled":
            return _failure(
                "NOT_FILLED",
                "Order is not fully filled.",
                broker_status=status,
            )

        filled_quantity = _number(
            getattr(order, "filled_qty", None)
        )

        fill_price = _number(
            getattr(order, "filled_avg_price", None)
        )

        if not filled_quantity or not fill_price:
            return _failure(
                "INVALID_FILL",
                "Broker fill quantity or average price is missing.",
            )

        expected_stop = round(
            fill_price * (1 - STOP_PERCENT), 2
        )

        expected_target = round(
            fill_price * (1 + TARGET_PERCENT), 2
        )

        legs = _get_order_legs(order)

        stop_price = None
        target_price = None
        stop_side_valid = False
        target_side_valid = False

        for leg in legs:
            order_type = _normalize(
                getattr(leg, "type", "")
            )

            side = _normalize(
                getattr(leg, "side", "")
            )

            if "stop" in order_type:
                stop_price = _number(
                    getattr(leg, "stop_price", None)
                )
                stop_side_valid = side == "sell"

            elif "limit" in order_type:
                target_price = _number(
                    getattr(leg, "limit_price", None)
                )
                target_side_valid = side == "sell"

        stop_matches = (
            stop_side_valid
            and stop_price is not None
            and abs(stop_price - expected_stop)
            <= PRICE_TOLERANCE
        )

        target_matches = (
            target_side_valid
            and target_price is not None
            and abs(target_price - expected_target)
            <= PRICE_TOLERANCE
        )

        protection_verified = (
            len(legs) == 2
            and stop_matches
            and target_matches
        )

        return {
            "approved": protection_verified,
            "protection_verified": protection_verified,
            "status": (
                "PROTECTION_VERIFIED"
                if protection_verified
                else "PROTECTION_REVIEW_REQUIRED"
            ),
            "order_id": str(order_id),
            "filled_quantity": filled_quantity,
            "average_fill_price": fill_price,
            "expected_stop_price": expected_stop,
            "expected_target_price": expected_target,
            "broker_stop_price": stop_price,
            "broker_target_price": target_price,
            "stop_matches": stop_matches,
            "target_matches": target_matches,
            "protective_legs_found": len(legs),
            "paper_only": True,
            "live_execution": False,
            "automatic_order_changes": False,
        }

    except Exception as exc:
        return _failure(
            "INSPECTION_FAILED",
            str(exc),
        )
