
import math

RISK_PER_TRADE = 0.005
MAX_POSITION_FRACTION = 0.10
DEFAULT_STOP_PERCENT = 0.01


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


def calculate_paper_quantity(
    equity,
    buying_power,
    entry_price,
    stop_percent=DEFAULT_STOP_PERCENT,
):
    equity = _number(equity)
    buying_power = _number(buying_power)
    entry_price = _number(entry_price)
    stop_percent = _number(stop_percent)

    if None in (equity, buying_power, entry_price, stop_percent):
        return {
            "approved": False,
            "quantity": 0,
            "reason": "Invalid account or price data.",
        }

    if stop_percent >= 0.05:
        return {
            "approved": False,
            "quantity": 0,
            "reason": "Stop distance is too large.",
        }

    risk_budget = equity * RISK_PER_TRADE
    max_position_value = equity * MAX_POSITION_FRACTION

    risk_based_value = risk_budget / stop_percent

    allowed_value = min(
        risk_based_value,
        max_position_value,
        buying_power,
    )

    quantity = math.floor(
        (allowed_value / entry_price) * 1000
    ) / 1000

    if quantity <= 0:
        return {
            "approved": False,
            "quantity": 0,
            "reason": "Position size is too small.",
        }

    position_value = quantity * entry_price
    estimated_risk = position_value * stop_percent

    if position_value > buying_power:
        return {
            "approved": False,
            "quantity": 0,
            "reason": "Insufficient buying power.",
        }

    return {
        "approved": True,
        "quantity": quantity,
        "entry_price": entry_price,
        "position_value": round(position_value, 2),
        "risk_budget": round(risk_budget, 2),
        "estimated_risk": round(estimated_risk, 2),
        "equity_fraction": round(position_value / equity, 4),
        "paper_only": True,
    }
