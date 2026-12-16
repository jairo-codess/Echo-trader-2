
# Commit message: Strengthen account and trade risk management

import math

from src.database import (
    initialize_database,
    record_account_snapshot,
    get_risk_state,
    log_risk_event,
)


# Account risk limits
MAX_RISK_PER_TRADE = 0.005
MAX_POSITION_FRACTION = 0.10
MAX_DAILY_LOSS = 0.02
MAX_DRAWDOWN = 0.10

MAX_OPEN_POSITIONS = 5
MAX_GROSS_EXPOSURE = 0.50

DEFAULT_STOP_PERCENT = 0.01
DEFAULT_TAKE_PROFIT_PERCENT = 0.02


def _number(value):
    if isinstance(value, bool):
        return None

    try:
        result = float(value)

        if not math.isfinite(result):
            return None

        return result

    except (TypeError, ValueError, OverflowError):
        return None


def _get_value(position, key, default=None):
    if isinstance(position, dict):
        return position.get(key, default)

    return getattr(position, key, default)


def _rejected(reason):
    return {
        "approved": False,
        "reason": reason,
        "quantity": 0,
        "risk_amount": 0,
        "position_value": 0,
        "stop_price": 0,
        "take_profit_price": 0,
    }


def calculate_position_size(
    equity,
    entry_price,
    side="LONG",
    stop_percent=DEFAULT_STOP_PERCENT,
    risk_percent=MAX_RISK_PER_TRADE,
    max_position_fraction=MAX_POSITION_FRACTION,
):
    side = str(side).upper()

    if side not in ("LONG", "SHORT"):
        return _rejected("Side must be LONG or SHORT.")

    equity = _number(equity)
    entry_price = _number(entry_price)
    stop_percent = _number(stop_percent)
    risk_percent = _number(risk_percent)
    max_position_fraction = _number(max_position_fraction)

    if None in (
        equity,
        entry_price,
        stop_percent,
        risk_percent,
        max_position_fraction,
    ):
        return _rejected("One or more sizing inputs are invalid.")

    if equity <= 0 or entry_price <= 0:
        return _rejected("Equity and entry price must be positive.")

    if not 0 < stop_percent < 1:
        return _rejected("Stop percentage must be between 0 and 100%.")

    if not 0 < risk_percent <= MAX_RISK_PER_TRADE:
        return _rejected("Risk exceeds the configured per-trade limit.")

    if not 0 < max_position_fraction <= MAX_POSITION_FRACTION:
        return _rejected("Position size exceeds the configured limit.")

    risk_amount = equity * risk_percent
    max_position_value = equity * max_position_fraction
    stop_distance = entry_price * stop_percent

    if stop_distance <= 0:
        return _rejected("Stop distance is invalid.")

    risk_quantity = math.floor(risk_amount / stop_distance)
    position_quantity = math.floor(
        max_position_value / entry_price
    )

    quantity = min(risk_quantity, position_quantity)

    if quantity < 1:
        return _rejected(
            "Account size is too small for this risk setup."
        )

    position_value = quantity * entry_price
    estimated_risk = quantity * stop_distance

    if side == "LONG":
        stop_price = entry_price * (1 - stop_percent)
        target_price = entry_price * (
            1 + DEFAULT_TAKE_PROFIT_PERCENT
        )
    else:
        stop_price = entry_price * (1 + stop_percent)
        target_price = entry_price * (
            1 - DEFAULT_TAKE_PROFIT_PERCENT
        )

    return {
        "approved": True,
        "reason": "Position sizing calculation passed.",
        "quantity": quantity,
        "risk_amount": round(estimated_risk, 2),
        "position_value": round(position_value, 2),
        "stop_price": round(stop_price, 4),
        "take_profit_price": round(target_price, 4),
    }


def update_account_risk_state(equity, buying_power):
    equity = _number(equity)
    buying_power = _number(buying_power)

    if equity is None or equity <= 0:
        return {
            "approved": False,
            "reason": "Cannot record an invalid account equity value.",
        }

    if buying_power is None or buying_power < 0:
        return {
            "approved": False,
            "reason": "Cannot record invalid buying power.",
        }

    try:
        initialize_database()

        record_account_snapshot(
            equity,
            buying_power,
        )

        return get_risk_status(equity)

    except Exception as error:
        return {
            "approved": False,
            "reason": f"Risk snapshot update failed: {error}",
        }


def get_risk_status(equity=None):
    try:
        state = get_risk_state()
    except Exception as error:
        return {
            "approved": False,
            "reason": f"Unable to retrieve risk baseline: {error}",
            "daily_loss_percent": None,
            "drawdown_percent": None,
            "daily_locked": True,
            "drawdown_locked": True,
        }

    if not isinstance(state, dict):
        return {
            "approved": False,
            "reason": "No reliable account baseline exists.",
            "daily_loss_percent": None,
            "drawdown_percent": None,
            "daily_locked": True,
            "drawdown_locked": True,
        }

    equity = _number(equity)

    if equity is None or equity <= 0:
        return {
            "approved": False,
            "reason": "Account equity is unavailable or invalid.",
            "daily_loss_percent": None,
            "drawdown_percent": None,
            "daily_locked": True,
            "drawdown_locked": True,
        }

    daily_start = _number(
        state.get("daily_start_equity")
    )

    high_water = _number(
        state.get("high_water_mark")
    )

    if (
        daily_start is None
        or high_water is None
        or daily_start <= 0
        or high_water <= 0
    ):
        return {
            "approved": False,
            "reason": "Invalid persisted risk baseline.",
            "daily_loss_percent": None,
            "drawdown_percent": None,
            "daily_locked": True,
            "drawdown_locked": True,
        }

    daily_loss = max(
        0,
        (daily_start - equity) / daily_start,
    )

    drawdown = max(
        0,
        (high_water - equity) / high_water,
    )

    daily_locked = daily_loss >= MAX_DAILY_LOSS
    drawdown_locked = drawdown >= MAX_DRAWDOWN

    reasons = []

    if daily_locked:
        reasons.append("Daily loss limit reached.")

    if drawdown_locked:
        reasons.append("Maximum drawdown limit reached.")

    return {
        "approved": not reasons,
        "reason": (
            " ".join(reasons)
            if reasons
            else "Risk limits passed."
        ),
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

    if not isinstance(positions, (list, tuple)):
        return _rejected("Invalid open positions collection.")

    equity = _number(equity)
    buying_power = _number(buying_power)
    entry_price = _number(entry_price)

    if not data_is_valid:
        return _rejected(
            "Market data is not eligible for a trade."
        )

    if not market_is_open:
        return _rejected(
            "Regular market session is not active."
        )

    if equity is None or equity <= 0:
        return _rejected("Account equity is invalid.")

    if buying_power is None or buying_power < 0:
        return _rejected("Buying power is invalid.")

    if entry_price is None or entry_price <= 0:
        return _rejected("Entry price is invalid.")

    if len(positions) >= MAX_OPEN_POSITIONS:
        return _rejected(
            "Maximum open-position limit reached."
        )

    status = get_risk_status(equity)

    if not status["approved"]:
        return _rejected(status["reason"])

    side = str(side).upper()

    if side == "SHORT":
        return _rejected(
            "Short selling is not approved. Borrow availability, "
            "margin eligibility, and short-order protections "
            "are not verified."
        )

    if side != "LONG":
        return _rejected(
            "Only LONG setups are currently eligible."
        )

    normalized_symbol = (
        str(symbol).strip().upper()
        if symbol is not None
        else None
    )

    if normalized_symbol:
        for position in positions:
            existing_symbol = str(
                _get_value(position, "symbol", "")
            ).strip().upper()

            if existing_symbol == normalized_symbol:
                return _rejected(
                    "An existing position already uses this symbol."
                )

    sizing = calculate_position_size(
        equity=equity,
        entry_price=entry_price,
        side=side,
    )

    if not sizing["approved"]:
        return sizing

    if sizing["position_value"] > buying_power:
        return _rejected(
            "Insufficient buying power for this position."
        )

    gross_exposure = 0.0

    for position in positions:
        market_value = _number(
            _get_value(position, "market_value")
        )

        if market_value is None:
            return _rejected(
                "Existing position exposure is unknown."
            )

        gross_exposure += abs(market_value)

    proposed_exposure = (
        gross_exposure + sizing["position_value"]
    )

    exposure_ratio = proposed_exposure / equity

    if exposure_ratio > MAX_GROSS_EXPOSURE:
        return _rejected(
            "Proposed trade would exceed the 50% "
            "gross exposure limit."
        )

    return {
        **sizing,
        "reason": "Trade passed account risk preview.",
        "gross_exposure": round(gross_exposure, 2),
        "proposed_exposure": round(proposed_exposure, 2),
        "exposure_ratio": round(exposure_ratio, 6),
        "max_gross_exposure": MAX_GROSS_EXPOSURE,
    }


def get_risk_settings():
    return {
        "max_risk_per_trade": MAX_RISK_PER_TRADE,
        "max_position_fraction": MAX_POSITION_FRACTION,
        "max_daily_loss": MAX_DAILY_LOSS,
        "max_drawdown": MAX_DRAWDOWN,
        "max_open_positions": MAX_OPEN_POSITIONS,
        "max_gross_exposure": MAX_GROSS_EXPOSURE,
        "stop_percent": DEFAULT_STOP_PERCENT,
        "take_profit_percent": DEFAULT_TAKE_PROFIT_PERCENT,
    }
