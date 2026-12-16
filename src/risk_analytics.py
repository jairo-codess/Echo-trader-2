
# Commit message: Strengthen portfolio risk analytics

import math


MAX_AGGREGATE_STOP_RISK = 0.015
MAX_OPEN_POSITIONS = 5
MAX_GROSS_EXPOSURE = 0.50


def _number(value):
    if isinstance(value, bool):
        return None

    try:
        number = float(value)

        if not math.isfinite(number):
            return None

        return number

    except (TypeError, ValueError, OverflowError):
        return None


def _get_value(position, key, default=None):
    if isinstance(position, dict):
        return position.get(key, default)

    return getattr(position, key, default)


def _validate_limits(max_positions, max_exposure, max_stop_risk):
    if isinstance(max_positions, bool):
        return False

    try:
        max_positions = int(max_positions)
    except (TypeError, ValueError, OverflowError):
        return False

    exposure = _number(max_exposure)
    stop_risk = _number(max_stop_risk)

    if max_positions < 1:
        return False

    if exposure is None or not 0 < exposure <= 1:
        return False

    if stop_risk is None or not 0 < stop_risk <= 1:
        return False

    return True


def _position_exposure(position):
    market_value = _number(
        _get_value(position, "market_value")
    )

    if market_value is not None:
        return abs(market_value)

    quantity = _number(
        _get_value(position, "qty")
    )

    current_price = _number(
        _get_value(position, "current_price")
    )

    if quantity is None or current_price is None:
        return None

    if current_price <= 0:
        return None

    return abs(quantity * current_price)


def _position_stop_risk(position):
    quantity = _number(
        _get_value(position, "qty")
    )

    entry_price = _number(
        _get_value(position, "avg_entry_price")
    )

    stop_price = _number(
        _get_value(position, "stop_price")
    )

    if None in (quantity, entry_price, stop_price):
        return None

    if quantity == 0 or entry_price <= 0 or stop_price <= 0:
        return None

    # Positive quantity represents LONG.
    # Negative quantity represents SHORT.
    if quantity > 0 and stop_price >= entry_price:
        return None

    if quantity < 0 and stop_price <= entry_price:
        return None

    return abs(entry_price - stop_price) * abs(quantity)


def analyze_portfolio_risk(
    positions,
    equity,
    max_positions=MAX_OPEN_POSITIONS,
    max_exposure=MAX_GROSS_EXPOSURE,
    max_stop_risk=MAX_AGGREGATE_STOP_RISK,
):
    positions = positions or []

    if not isinstance(positions, (list, tuple)):
        positions = []

        return {
            "approved": False,
            "reason": "Invalid positions collection.",
            "position_count": 0,
            "gross_exposure": None,
            "exposure_ratio": None,
            "aggregate_stop_risk": None,
            "stop_risk_ratio": None,
            "unknown_exposure_count": 0,
            "unknown_stop_count": 0,
            "stop_verified": False,
        }

    equity = _number(equity)

    if equity is None or equity <= 0:
        return {
            "approved": False,
            "reason": "Account equity is invalid or unavailable.",
            "position_count": len(positions),
            "gross_exposure": None,
            "exposure_ratio": None,
            "aggregate_stop_risk": None,
            "stop_risk_ratio": None,
            "unknown_exposure_count": 0,
            "unknown_stop_count": 0,
            "stop_verified": False,
        }

    if not _validate_limits(
        max_positions,
        max_exposure,
        max_stop_risk,
    ):
        return {
            "approved": False,
            "reason": "Risk configuration contains invalid limits.",
            "position_count": len(positions),
            "gross_exposure": None,
            "exposure_ratio": None,
            "aggregate_stop_risk": None,
            "stop_risk_ratio": None,
            "unknown_exposure_count": 0,
            "unknown_stop_count": 0,
            "stop_verified": False,
        }

    position_count = len(positions)

    gross_exposure = 0.0
    aggregate_stop_risk = 0.0

    unknown_exposure_count = 0
    unknown_stop_count = 0

    for position in positions:

        exposure = _position_exposure(position)

        if exposure is None:
            unknown_exposure_count += 1
        else:
            gross_exposure += exposure

        stop_risk = _position_stop_risk(position)

        if stop_risk is None:
            unknown_stop_count += 1
        else:
            aggregate_stop_risk += stop_risk

    exposure_ratio = gross_exposure / equity
    stop_risk_ratio = aggregate_stop_risk / equity

    reasons = []

    if position_count >= max_positions:
        reasons.append(
            "Maximum open-position limit reached."
        )

    if unknown_exposure_count > 0:
        reasons.append(
            "One or more positions have unknown exposure."
        )

    if exposure_ratio >= max_exposure:
        reasons.append(
            "Gross portfolio exposure reached its limit."
        )

    if unknown_stop_count > 0:
        reasons.append(
            "One or more positions have unknown stop risk."
        )

    if stop_risk_ratio >= max_stop_risk:
        reasons.append(
            "Aggregate portfolio stop risk reached its limit."
        )

    approved = len(reasons) == 0

    return {
        "approved": approved,
        "reason": (
            "Portfolio risk checks passed."
            if approved
            else " ".join(reasons)
        ),

        "position_count": position_count,
        "max_positions": max_positions,

        "gross_exposure": round(gross_exposure, 2),
        "exposure_ratio": round(exposure_ratio, 6),
        "max_exposure": max_exposure,

        "aggregate_stop_risk": round(
            aggregate_stop_risk,
            2,
        ),
        "stop_risk_ratio": round(
            stop_risk_ratio,
            6,
        ),
        "max_stop_risk": max_stop_risk,

        "unknown_exposure_count": unknown_exposure_count,
        "unknown_stop_count": unknown_stop_count,

        # This module estimates risk; it does not verify
        # protective orders with the broker.
        "stop_verified": False,
    }
