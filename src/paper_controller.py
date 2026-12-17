
import math

from src.paper_preflight import run_paper_preflight
from src.paper_executor import submit_paper_order
from src.paper_daily_lock import enforce_daily_loss_lock


def _valid_positive(value):
    if isinstance(value, bool):
        return None

    try:
        number = float(value)
        if math.isfinite(number) and number > 0:
            return number
    except (TypeError, ValueError):
        pass

    return None


def prepare_paper_trade(
    opportunity,
    final_approval,
    market_status,
    equity,
    buying_power,
    daily_start_equity,
    current_equity,
    trades_today,
):
    if not isinstance(opportunity, dict):
        return {"approved": False, "reason": "Invalid opportunity."}

    if not isinstance(final_approval, dict):
        return {"approved": False, "reason": "Missing final approval."}

    if final_approval.get("approved") is not True:
        return {"approved": False, "reason": "Safety gate rejected trade."}

    if not isinstance(market_status, dict):
        return {"approved": False, "reason": "Missing market status."}

    if market_status.get("session") not in ("REG", "REGULAR"):
        return {"approved": False, "reason": "Regular session not confirmed."}

    signal = opportunity.get("result", opportunity)

    if not isinstance(signal, dict):
        return {"approved": False, "reason": "Invalid signal."}

    if str(signal.get("decision", "")).upper() != "LONG":
        return {"approved": False, "reason": "Only LONG trades are supported."}

    symbol = str(signal.get("symbol", "")).strip().upper()
    entry_price = signal.get("price")

    if not symbol or not symbol.isalnum():
        return {"approved": False, "reason": "Invalid symbol."}

    if _valid_positive(entry_price) is None:
        return {"approved": False, "reason": "Invalid entry price."}

    starting_equity = _valid_positive(daily_start_equity)
    latest_equity = _valid_positive(current_equity)

    if starting_equity is None or latest_equity is None:
        return {"approved": False, "reason": "Invalid daily equity values."}

    # Enforce the persistent daily loss lock before preparing a trade.
    daily_lock = enforce_daily_loss_lock(
        starting_equity,
        latest_equity,
    )

    if daily_lock.get("success") is not True:
        return {
            "approved": False,
            "reason": daily_lock.get("reason", "Daily lock check failed."),
        }

    if daily_lock.get("locked") is True:
        return {
            "approved": False,
            "reason": daily_lock.get("reason", "Daily loss limit reached."),
        }

    preflight = run_paper_preflight(
        equity=equity,
        buying_power=buying_power,
        entry_price=entry_price,
        daily_start_equity=starting_equity,
        current_equity=latest_equity,
        trades_today=trades_today,
        stop_percent=0.01,
    )

    if preflight.get("approved") is not True:
        return {
            "approved": False,
            "reason": preflight.get("reason", "Preflight rejected."),
            "preflight": preflight,
        }

    return {
        "approved": True,
        "symbol": symbol,
        "quantity": preflight["quantity"],
        "approval": final_approval,
        "market_is_open": True,
        "preflight": preflight,
        "daily_start_equity": starting_equity,
        "current_equity": latest_equity,
        "paper_only": True,
        "order_submitted": False,
    }


def execute_prepared_paper_trade(
    prepared,
    manual_confirmed=False,
):
    if manual_confirmed is not True:
        return {
            "success": False,
            "error": "Explicit manual confirmation required.",
            "paper_only": True,
        }

    if not isinstance(prepared, dict):
        return {"success": False, "error": "Invalid prepared trade."}

    if prepared.get("approved") is not True:
        return {"success": False, "error": "Trade was not approved."}

    if prepared.get("paper_only") is not True:
        return {"success": False, "error": "Paper-only check failed."}

    # Recheck the daily lock immediately before submission.
    daily_lock = enforce_daily_loss_lock(
        prepared.get("daily_start_equity"),
        prepared.get("current_equity"),
    )

    if daily_lock.get("success") is not True:
        return {
            "success": False,
            "error": daily_lock.get("reason", "Daily lock check failed."),
            "paper_only": True,
        }

    if daily_lock.get("locked") is True:
        return {
            "success": False,
            "error": daily_lock.get("reason", "Daily loss limit reached."),
            "paper_only": True,
        }

    return submit_paper_order(
        symbol=prepared["symbol"],
        quantity=prepared["quantity"],
        approval=prepared["approval"],
        market_is_open=prepared["market_is_open"],
    )
