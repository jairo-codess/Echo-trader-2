
from datetime import datetime, timezone

from src.paper_executor import get_paper_client
from src.paper_trade_ledger import get_paper_trades_today


def get_paper_account_state():
    """
    Read-only account snapshot for ECHO paper preflight.
    Uses Alpaca's previous-close equity as the daily
    reference until an intraday baseline is persisted.
    """

    try:
        client = get_paper_client()
        account = client.get_account()

        if getattr(account, "account_blocked", False):
            raise RuntimeError("Paper account is blocked.")

        if getattr(account, "trading_blocked", False):
            raise RuntimeError("Paper trading is blocked.")

        equity = float(account.equity)
        buying_power = float(account.buying_power)
        daily_reference = float(account.last_equity)

        if min(equity, buying_power, daily_reference) <= 0:
            raise ValueError("Invalid account values.")

        trades_today = get_paper_trades_today()

        if isinstance(trades_today, bool):
            raise ValueError("Invalid daily trade count.")

        trades_today = int(trades_today)

        if trades_today < 0:
            raise ValueError("Negative daily trade count.")

        return {
            "success": True,
            "paper_only": True,
            "equity": equity,
            "buying_power": buying_power,
            "daily_start_equity": daily_reference,
            "daily_reference_type": "previous_close_equity",
            "current_equity": equity,
            "trades_today": trades_today,
            "captured_at": datetime.now(
                timezone.utc
            ).isoformat(),
        }

    except Exception as exc:
        return {
            "success": False,
            "paper_only": True,
            "error": str(exc),
        }
