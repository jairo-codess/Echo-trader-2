
import math


DEFAULT_STOP_PERCENT = 0.01
DEFAULT_TARGET_PERCENT = 0.02


def _valid_number(value):
    try:
        number = float(value)
        if math.isfinite(number) and number > 0:
            return number
    except (TypeError, ValueError):
        pass

    return None


def build_paper_exit_plan(
    entry_price,
    side="LONG",
    stop_percent=DEFAULT_STOP_PERCENT,
    target_percent=DEFAULT_TARGET_PERCENT,
):
    entry = _valid_number(entry_price)
    stop_pct = _valid_number(stop_percent)
    target_pct = _valid_number(target_percent)

    if entry is None:
        return {"approved": False, "reason": "Invalid entry price."}

    if stop_pct is None or target_pct is None:
        return {"approved": False, "reason": "Invalid exit percentages."}

    if stop_pct >= 1:
        return {"approved": False, "reason": "Stop percentage is too large."}

    if target_pct <= 0:
        return {"approved": False, "reason": "Invalid target percentage."}

    side = str(side).upper().strip()

    if side != "LONG":
        return {
            "approved": False,
            "reason": "Only LONG exit plans are supported.",
        }

    stop_price = entry * (1 - stop_pct)
    target_price = entry * (1 + target_pct)

    if not (0 < stop_price < entry < target_price):
        return {"approved": False, "reason": "Invalid exit price structure."}

    return {
        "approved": True,
        "symbol_side": side,
        "entry_price": entry,
        "stop_loss_price": stop_price,
        "take_profit_price": target_price,
        "stop_percent": stop_pct,
        "target_percent": target_pct,
        "risk_reward_ratio": target_pct / stop_pct,
        "paper_only": True,
        "live_execution": False,
    }
