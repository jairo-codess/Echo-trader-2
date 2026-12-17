
def verify_paper_bracket(order_id):
    if not order_id:
        return {
            "verified": False,
            "reason": "Missing broker order ID.",
            "paper_only": True,
        }

    try:
        from src.paper_executor import get_paper_client

        client = get_paper_client()

        order = client.get_order_by_id(order_id)

        if str(order.order_class).lower() != "bracket":
            return {
                "verified": False,
                "reason": "Broker order is not a bracket order.",
                "order_id": str(order_id),
                "paper_only": True,
            }

        legs = getattr(order, "legs", None) or []

        if len(legs) != 2:
            return {
                "verified": False,
                "reason": "Both protective order legs were not found.",
                "order_id": str(order_id),
                "legs_found": len(legs),
                "paper_only": True,
            }

        stop_found = False
        target_found = False

        for leg in legs:
            order_type = str(leg.type).lower()
            side = str(leg.side).lower()

            if side != "sell":
                continue

            if "stop" in order_type:
                stop_found = True

            if "limit" in order_type:
                target_found = True

        if not stop_found or not target_found:
            return {
                "verified": False,
                "reason": "Stop-loss or take-profit leg is missing.",
                "stop_found": stop_found,
                "target_found": target_found,
                "paper_only": True,
            }

        return {
            "verified": True,
            "order_id": str(order.id),
            "order_status": str(order.status),
            "filled_quantity": str(order.filled_qty),
            "filled_average_price": (
                str(order.filled_avg_price)
                if order.filled_avg_price is not None
                else None
            ),
            "stop_found": True,
            "target_found": True,
            "paper_only": True,
            "live_execution": False,
        }

    except Exception as exc:
        return {
            "verified": False,
            "reason": f"Broker verification failed: {exc}",
            "paper_only": True,
        }
