
from src.paper_executor import get_paper_client


def _normalize(value):
    return str(value or "").lower().split(".")[-1]


def _result(verified, reason, **extra):
    return {
        "verified": verified,
        "protection_verified": verified,
        "reason": reason,
        "paper_only": True,
        "live_execution": False,
        **extra,
    }


def verify_paper_bracket(order_id):
    if not order_id:
        return _result(
            False,
            "Missing broker order ID.",
        )

    try:
        client = get_paper_client()
        order = client.get_order_by_id(str(order_id))

        if _normalize(
            getattr(order, "order_class", "")
        ) != "bracket":
            return _result(
                False,
                "Broker order is not a bracket order.",
                order_id=str(order_id),
            )

        legs = list(getattr(order, "legs", None) or [])

        if len(legs) != 2:
            return _result(
                False,
                "Expected exactly two protective bracket legs.",
                order_id=str(order_id),
                legs_found=len(legs),
            )

        stop_found = False
        target_found = False

        for leg in legs:
            order_type = _normalize(
                getattr(leg, "type", "")
            )
            side = _normalize(
                getattr(leg, "side", "")
            )

            if side != "sell":
                continue

            if "stop" in order_type:
                stop_found = True

            if "limit" in order_type:
                target_found = True

        verified = stop_found and target_found

        return _result(
            verified,
            (
                "Both protective bracket legs detected."
                if verified
                else "Protective bracket legs are missing or invalid."
            ),
            order_id=str(getattr(order, "id", order_id)),
            order_status=_normalize(
                getattr(order, "status", "")
            ),
            filled_quantity=str(
                getattr(order, "filled_qty", "")
            ),
            filled_average_price=(
                str(order.filled_avg_price)
                if getattr(order, "filled_avg_price", None)
                is not None
                else None
            ),
            stop_found=stop_found,
            target_found=target_found,
            legs_found=len(legs),
        )

    except Exception as exc:
        return _result(
            False,
            f"Broker verification failed: {exc}",
        )
