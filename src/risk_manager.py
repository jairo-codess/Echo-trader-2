
MAX_RISK_PER_TRADE = 0.005
MAX_POSITION_FRACTION = 0.10
MAX_DAILY_LOSS = 0.02
MAX_DRAWDOWN = 0.10

DEFAULT_STOP_PERCENT = 0.01
DEFAULT_TAKE_PROFIT_PERCENT = 0.02


def calculate_position_size(
    equity,
    entry_price,
    stop_percent=DEFAULT_STOP_PERCENT,
    risk_percent=MAX_RISK_PER_TRADE,
    max_position_fraction=MAX_POSITION_FRACTION
):
    if equity <= 0 or entry_price <= 0:
        return {
            "approved": False,
            "reason": "Invalid account equity or entry price.",
            "quantity": 0,
            "risk_amount": 0,
            "position_value": 0,
            "stop_price": 0,
            "take_profit_price": 0,
        }

    if stop_percent <= 0 or risk_percent <= 0:
        return {
            "approved": False,
            "reason": "Risk percentages must be positive.",
            "quantity": 0,
            "risk_amount": 0,
            "position_value": 0,
            "stop_price": 0,
            "take_profit_price": 0,
        }

    risk_amount = equity * risk_percent
    max_position_value = equity * max_position_fraction

    stop_distance = entry_price * stop_percent

    risk_based_quantity = int(risk_amount / stop_distance)
    position_limited_quantity = int(
        max_position_value / entry_price
    )

    quantity = min(
        risk_based_quantity,
        position_limited_quantity
    )

    position_value = quantity * entry_price
    estimated_risk = quantity * stop_distance

    stop_price = entry_price * (1 - stop_percent)
    take_profit_price = (
        entry_price * (1 + DEFAULT_TAKE_PROFIT_PERCENT)
    )

    if quantity < 1:
        return {
            "approved": False,
            "reason": "Account size is too small for this risk setup.",
            "quantity": 0,
            "risk_amount": risk_amount,
            "position_value": 0,
            "stop_price": stop_price,
            "take_profit_price": take_profit_price,
        }

    return {
        "approved": True,
        "reason": "Position sizing calculation passed.",
        "quantity": quantity,
        "risk_amount": estimated_risk,
        "position_value": position_value,
        "stop_price": stop_price,
        "take_profit_price": take_profit_price,
    }


def get_risk_settings():
    return {
        "max_risk_per_trade": MAX_RISK_PER_TRADE,
        "max_position_fraction": MAX_POSITION_FRACTION,
        "max_daily_loss": MAX_DAILY_LOSS,
        "max_drawdown": MAX_DRAWDOWN,
        "stop_percent": DEFAULT_STOP_PERCENT,
        "take_profit_percent": DEFAULT_TAKE_PROFIT_PERCENT,
    }
