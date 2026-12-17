
from src.paper_executor import get_paper_client


def _normalize(value):
    return str(value or "").lower().split(".")[-1]


def verify_paper_bracket(order_id):
    if not order_id:
        return {
            "verified": False,
            "reason": "Missing broker order ID.",
            "paper_only": True,
            "live_execution": False,
        }

    try:
        client = get_paper_client()
        order = client.get_order_by_id(str(order_id))

        if _normalize(getattr(order, "order_class", "")) != "bracket":
            return {
                "verified": False,
                "reason": "Broker order is not a bracket order.",
                "order_id": str(order_id),
                "paper_only": True,
                "live_execution": False,
            }

        legs = list(getattr(order, "legs", None) or [])

        stop_found = False
        target_found = False

        for leg in legs:
            order_type = _normalize(getattr(leg, "type", ""))
            side = _normalize(getattr(leg, "side", ""))

            if side != "sell":
                continue

            if "stop" in order_type:
                stop_found = True

            if "limit" in order_type:
                target_found = True

        verified = (
            len(legs) == 2
            and stop_found
            and target_found
        )

        return {
            "verified": verified,
            "reason": (
                "Both protective legs detected."
                if verified
                else "Protective bracket legs are missing or invalid."
            ),
            "order_id": str(getattr(order, "id", order_id)),
            "order_status": _normalize(getattr(order, "status", "")),
            "filled_quantity": str(getattr(order, "filled_qty", "")),
            "filled_average_price": (
                str(order.filled_avg_price)
                if getattr(order, "filled_avg_price", None) is not None
                else None
            ),
            "stop_found": stop_found,
            "target_found": target_found,
            "legs_found": len(legs),
            "paper_only": True,
            "live_execution": False,
        }

    except Exception as exc:
        return {
            "verified": False,
            "reason": f"Broker verification failed: {exc}",
            "paper_only": True,
            "live_execution": False,
        }
