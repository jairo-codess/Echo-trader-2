
import math
from datetime import datetime, timezone


MAX_DAILY_TRADES = 5
MAX_DAILY_LOSS_PERCENT = 0.02


def _valid_number(value):
    if isinstance(value, bool):
        return None

    try:
        number = float(value)

        if math.isfinite(number):
            return number

    except (TypeError, ValueError):
        pass

    return None


def evaluate_paper_trade_limits(
    daily_start_equity,
    current_equity,
    trades_today,
):
    start = _valid_number(daily_start_equity)
    current = _valid_number(current_equity)
    trades_value = _valid_number(trades_today)

    if (
        start is None
        or current is None
        or trades_value is None
        or start <= 0
        or current <= 0
        or trades_value < 0
        or not trades_value.is_integer()
    ):
        return {
            "approved": False,
            "reason": "Invalid daily risk information.",
            "paper_only": True,
            "live_execution": False,
        }

    trades = int(trades_value)

    daily_loss = max(0.0, start - current)
    daily_loss_percent = daily_loss / start

    if daily_loss_percent >= MAX_DAILY_LOSS_PERCENT:
        return {
            "approved": False,
            "reason": "Daily loss limit reached.",
            "daily_loss_percent": round(
                daily_loss_percent * 100, 2
            ),
            "paper_only": True,
            "live_execution": False,
        }

    if trades >= MAX_DAILY_TRADES:
        return {
            "approved": False,
            "reason": "Maximum daily trades reached.",
            "trades_today": trades,
            "paper_only": True,
            "live_execution": False,
        }

    return {
        "approved": True,
        "trades_today": trades,
        "remaining_trades": MAX_DAILY_TRADES - trades,
        "daily_loss_percent": round(
            daily_loss_percent * 100, 2
        ),
        "checked_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "paper_only": True,
        "live_execution": False,
    }
