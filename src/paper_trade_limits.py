
from datetime import datetime, timezone

MAX_DAILY_TRADES = 5
MAX_DAILY_LOSS_PERCENT = 0.02


def evaluate_paper_trade_limits(
    daily_start_equity,
    current_equity,
    trades_today,
):
    try:
        start = float(daily_start_equity)
        current = float(current_equity)
        trades = int(trades_today)

        if (
            start <= 0
            or current <= 0
            or trades < 0
        ):
            raise ValueError("Invalid risk values.")

    except (TypeError, ValueError):
        return {
            "approved": False,
            "reason": "Invalid daily risk information.",
        }

    daily_loss = max(0.0, start - current)
    daily_loss_percent = daily_loss / start

    if daily_loss_percent >= MAX_DAILY_LOSS_PERCENT:
        return {
            "approved": False,
            "reason": "Daily loss limit reached.",
            "daily_loss_percent": round(
                daily_loss_percent * 100, 2
            ),
        }

    if trades >= MAX_DAILY_TRADES:
        return {
            "approved": False,
            "reason": "Maximum daily trades reached.",
            "trades_today": trades,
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
    }
