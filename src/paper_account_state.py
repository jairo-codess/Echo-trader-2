
from datetime import datetime, timezone

from src.paper_executor import get_paper_client
from src.paper_trade_ledger import get_paper_trades_today
from src.paper_daily_baseline import get_or_create_daily_baseline


def get_paper_account_state():
    """
    Read-only Alpaca paper account snapshot.
    Uses a persistent daily equity baseline.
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

        if equity <= 0 or buying_power < 0:
            raise ValueError("Invalid account values.")

        baseline = get_or_create_daily_baseline(equity)

        if baseline.get("success") is not True:
            raise RuntimeError(
                "Daily equity baseline unavailable: "
                + baseline.get("error", "Unknown error")
            )

        starting_equity = float(
            baseline["starting_equity"]
        )

        if starting_equity <= 0:
            raise ValueError("Invalid daily starting equity.")

        trades_today = get_paper_trades_today()

        if isinstance(trades_today, bool):
            raise ValueError("Invalid daily trade count.")

        trades_today = int(trades_today)

        if trades_today < 0:
            raise ValueError("Negative daily trade count.")

        daily_change = equity - starting_equity

        daily_change_percent = (
            daily_change / starting_equity
        ) * 100

        return {
            "success": True,
            "paper_only": True,
            "equity": equity,
            "buying_power": buying_power,
            "daily_start_equity": starting_equity,
            "current_equity": equity,
            "daily_change": daily_change,
            "daily_change_percent": daily_change_percent,
            "trades_today": trades_today,
            "baseline_created_today": baseline[
                "created_today"
            ],
            "trading_date": baseline["trading_date"],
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
