
def _number(value, default=0.0):
    try:
        result = float(value)
        return result if result == result else default
    except (TypeError, ValueError):
        return default


def get_portfolio_summary(positions):
    """
    Summarizes broker-reported open positions.
    This does not assume positions have ECHO-managed stop losses.
    """

    positions = positions or []

    total_exposure = 0.0
    total_unrealized_pnl = 0.0
    position_details = []
    unknown_market_values = 0

    for position in positions:
        symbol = str(
            getattr(position, "symbol", "UNKNOWN")
        ).upper()

        quantity = _number(
            getattr(position, "qty", 0)
        )

        market_value_raw = getattr(
            position, "market_value", None
        )

        if market_value_raw is None:
            unknown_market_values += 1
            market_value = None
        else:
            market_value = abs(_number(market_value_raw))
            total_exposure += market_value

        unrealized_pnl = _number(
            getattr(position, "unrealized_pl", 0)
        )

        total_unrealized_pnl += unrealized_pnl

        position_details.append({
            "symbol": symbol,
            "quantity": quantity,
            "side": str(
                getattr(position, "side", "UNKNOWN")
            ),
            "market_value": market_value,
            "average_entry": _number(
                getattr(position, "avg_entry_price", 0)
            ),
            "current_price": _number(
                getattr(position, "current_price", 0)
            ),
            "unrealized_pnl": unrealized_pnl,
            "unrealized_pnl_percent": _number(
                getattr(position, "unrealized_plpc", 0)
            ) * 100,
        })

    position_details.sort(
        key=lambda item: (
            item["market_value"] or 0
        ),
        reverse=True,
    )

    largest_position = (
        position_details[0]
        if position_details else None
    )

    return {
        "position_count": len(position_details),
        "total_exposure": total_exposure,
        "total_unrealized_pnl": total_unrealized_pnl,
        "unknown_market_values": unknown_market_values,
        "largest_position": largest_position,
        "positions": position_details,
        "risk_visibility": (
            "INCOMPLETE"
            if unknown_market_values
            else "BROKER VALUES AVAILABLE"
        ),
    }


def calculate_exposure_percent(exposure, equity):
    if equity is None or equity <= 0:
        return None

    return round(
        (max(0, exposure) / equity) * 100,
        2,
    )
