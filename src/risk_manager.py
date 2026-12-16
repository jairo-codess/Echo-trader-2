
from src.database import (
    initialize_database,
    record_account_snapshot,
    get_risk_state,
    log_risk_event,
)

MAX_RISK_PER_TRADE = 0.005
MAX_POSITION_FRACTION = 0.10
MAX_DAILY_LOSS = 0.02
MAX_DRAWDOWN = 0.10

DEFAULT_STOP_PERCENT = 0.01
DEFAULT_TAKE_PROFIT_PERCENT = 0.02


def calculate_position_size(
    equity,
    entry_price,
    side="LONG",
    stop_percent=DEFAULT_STOP_PERCENT,
    risk_percent=MAX_RISK_PER_TRADE,
    max_position_fraction=MAX_POSITION_FRACTION,
):
    side = str(side).upper()

    def rejected(reason):
        return {
            "approved": False,
            "reason": reason,
            "quantity": 0,
            "risk_amount": 0,
            "position_value": 0,
            "stop_price": 0,
            "take_profit_price": 0,
        }

    if side not in ("LONG", "SHORT"):
        return rejected("Side must be LONG or SHORT.")

    if equity <= 0 or entry_price <= 0:
        return rejected("Invalid equity or entry price.")

    if not 0 < stop_percent < 1:
        return rejected("Stop percentage must be between 0 and 100%.")

    if not 0 < risk_percent <= MAX_RISK_PER_TRADE:
        return rejected("Risk exceeds the configured per-trade limit.")

    if not 0 < max_position_fraction <= MAX_POSITION_FRACTION:
        return rejected("Position size exceeds the configured limit.")

    risk_amount = equity * risk_percent
    max_position_value = equity * max_position_fraction
    stop_distance = entry_price * stop_percent

    risk_quantity = int(risk_amount / stop_distance)
    position_quantity = int(max_position_value / entry_price)
    quantity = min(risk_quantity, position_quantity)

    position_value = quantity * entry_price
    estimated_risk = quantity * stop_distance

    if side == "LONG":
        stop_price = entry_price * (1 - stop_percent)
        target_price = entry_price * (1 + DEFAULT_TAKE_PROFIT_PERCENT)
    else:
        stop_price = entry_price * (1 + stop_percent)
        target_price = entry_price * (1 - DEFAULT_TAKE_PROFIT_PERCENT)

    if quantity < 1:
        return rejected("Account size is too small for this risk setup.")

    return {
        "approved": True,
        "reason": "Position sizing calculation passed.",
        "quantity": quantity,
        "risk_amount": estimated_risk,
        "position_value": position_value,
        "stop_price": stop_price,
        "take_profit_price": target_price,
    }


def update_account_risk_state(equity, buying_power):
    initialize_database()
    record_account_snapshot(equity, buying_power)
    return get_risk_status(equity)


def get_risk_status(equity=None):
    state = get_risk_state()

    if state is None:
        return {
            "approved": False,
            "reason": "No reliable account baseline exists.",
            "daily_loss_percent": None,
            "drawdown_percent": None,
            "daily_locked": True,
            "drawdown_locked": True,
        }

    if equity is None or equity <= 0:
        return {
            "approved": False,
            "reason": "Account equity is unavailable.",
            "daily_loss_percent": None,
            "drawdown_percent": None,
            "daily_locked": True,
            "drawdown_locked": True,
        }

    daily_start = float(state["daily_start_equity"])
    high_water = float(state["high_water_mark"])

    if daily_start <= 0 or high_water <= 0:
        return {
            "approved": False,
            "reason": "Invalid persisted risk baseline.",
            "daily_loss_percent": None,
            "drawdown_percent": None,
            "daily_locked": True,
            "drawdown_locked": True,
        }

    daily_loss = max(0, (daily_start - equity) / daily_start)
    drawdown = max(0, (high_water - equity) / high_water)

    daily_locked = daily_loss >= MAX_DAILY_LOSS
    drawdown_locked = drawdown >= MAX_DRAWDOWN

    reasons = []

    if daily_locked:
        reasons.append("Daily loss limit reached.")

    if drawdown_locked:
        reasons.append("Maximum drawdown limit reached.")

    return {
        "approved": not reasons,
        "reason": " ".join(reasons) if reasons else "Risk limits passed.",
        "daily_loss_percent": daily_loss,
        "drawdown_percent": drawdown,
        "daily_locked": daily_locked,
        "drawdown_locked": drawdown_locked,
        "daily_start_equity": daily_start,
        "high_water_mark": high_water,
    }


def evaluate_trade(
    equity,
    buying_power,
    entry_price,
    side,
    positions=None,
    symbol=None,
    data_is_valid=False,
    market_is_open=False,
):
    positions = positions or []

    def blocked(reason):
        return {
            "approved": False,
            "reason": reason,
            "quantity": 0,
            "risk_amount": 0,
            "position_value": 0,
            "stop_price": 0,
            "take_profit_price": 0,
        }

    if not data_is_valid:
        return blocked("Market data is not eligible for a trade.")

    if not market_is_open:
        return blocked("Regular market session is not active.")

    if equity <= 0 or buying_power < 0:
        return blocked("Account equity or buying power is invalid.")

    status = get_risk_status(equity)

    if not status["approved"]:
        return blocked(status["reason"])

    side = str(side).upper()
    if side == "SHORT":
        return blocked(
            "Short selling is not approved by this preview. "
            "Borrow availability and margin eligibility are not verified."
        )

    if side != "LONG":
        return blocked("Only LONG setups are currently eligible.")

    if symbol and any(
        str(getattr(position, "symbol", "")).upper() == symbol.upper()
        for position in positions
    ):
        return blocked("An existing position already uses this symbol.")

    sizing = calculate_position_size(
        equity=equity,
        entry_price=entry_price,
        side=side,
    )

    if not sizing["approved"]:
        return sizing

    if sizing["position_value"] > buying_power:
        return blocked("Insufficient buying power for this position.")

    gross_exposure = sum(
        abs(float(getattr(position, "market_value", 0) or 0))
        for position in positions
    )

    if gross_exposure + sizing["position_value"] > equity:
        return blocked("Total account exposure limit would be exceeded.")

    return sizing


def get_risk_settings():
    return {
        "max_risk_per_trade": MAX_RISK_PER_TRADE,
        "max_position_fraction": MAX_POSITION_FRACTION,
        "max_daily_loss": MAX_DAILY_LOSS,
        "max_drawdown": MAX_DRAWDOWN,
        "stop_percent": DEFAULT_STOP_PERCENT,
        "take_profit_percent": DEFAULT_TAKE_PROFIT_PERCENT,
    }
