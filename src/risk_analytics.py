
import math

MAX_AGGREGATE_STOP_RISK = 0.015
MAX_OPEN_POSITIONS = 5
MAX_GROSS_EXPOSURE = 0.50


def _number(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def _get_value(position, key, default=None):
    if isinstance(position, dict):
        return position.get(key, default)
    return getattr(position, key, default)


def analyze_portfolio_risk(
    positions,
    equity,
    max_positions=MAX_OPEN_POSITIONS,
    max_exposure=MAX_GROSS_EXPOSURE,
    max_stop_risk=MAX_AGGREGATE_STOP_RISK,
):
    positions = list(positions or [])
    equity = _number(equity)

    if equity is None or equity <= 0:
        return {
            "approved": False,
            "status": "BLOCKED",
            "reasons": ["Account equity is invalid."],
            "position_count": len(positions),
            "gross_exposure": 0,
            "exposure_percent": 0,
            "aggregate_stop_risk": None,
            "unknown_stop_positions": [],
        }

    gross_exposure = 0.0
    aggregate_stop_risk = 0.0
    unknown_stop_positions = []
    reasons = []
    position_details = []

    for position in positions:
        symbol = str(_get_value(position, "symbol", "UNKNOWN"))
        market_value = _number(_get_value(position, "market_value"))

        if market_value is None:
            unknown_stop_positions.append(symbol)
            continue

        gross_exposure += abs(market_value)

        quantity = _number(_get_value(position, "qty"))
        entry = _number(_get_value(position, "avg_entry_price"))
        stop = _number(_get_value(position, "stop_price"))

        if quantity is None or entry is None or stop is None or entry <= 0:
            unknown_stop_positions.append(symbol)
            position_details.append({
                "symbol": symbol,
                "stop_verified": False,
                "stop_risk": None,
            })
            continue

        stop_risk = abs(entry - stop) * abs(quantity)
        aggregate_stop_risk += stop_risk

        position_details.append({
            "symbol": symbol,
            "stop_verified": False,
            "stop_risk": round(stop_risk, 2),
        })

    exposure_percent = gross_exposure / equity
    stop_risk_percent = aggregate_stop_risk / equity

    if len(positions) >= max_positions:
        reasons.append("Maximum open-position limit reached.")

    if exposure_percent >= max_exposure:
        reasons.append("Portfolio gross-exposure limit reached.")

    if unknown_stop_positions:
        reasons.append(
            "Stop-loss risk is unknown for: "
            + ", ".join(sorted(set(unknown_stop_positions)))
        )

    if stop_risk_percent >= max_stop_risk:
        reasons.append("Combined stop-loss risk limit reached.")

    approved = len(reasons) == 0

    return {
        "approved": approved,
        "status": "CLEAR" if approved else "BLOCKED",
        "reasons": reasons,
        "position_count": len(positions),
        "gross_exposure": round(gross_exposure, 2),
        "exposure_percent": round(exposure_percent * 100, 2),
        "aggregate_stop_risk": round(aggregate_stop_risk, 2),
        "aggregate_stop_risk_percent": round(stop_risk_percent * 100, 2),
        "unknown_stop_positions": sorted(set(unknown_stop_positions)),
        "position_details": position_details,
    }
