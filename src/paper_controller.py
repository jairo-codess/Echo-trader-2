
from datetime import datetime, timezone

from src.paper_preflight import run_paper_preflight
from src.paper_executor import submit_paper_order
from src.paper_daily_lock import enforce_daily_loss_lock
from src.paper_account_state import get_paper_account_state
from src.paper_exit_plan import build_paper_exit_plan
from src.paper_market_guard import validate_current_paper_market
from src.paper_signal_guard import validate_signal_freshness
from src.final_approval import APPROVAL_MAX_AGE_SECONDS


def validate_approval_freshness(approval):
    if not isinstance(approval, dict):
        return {
            "approved": False,
            "reason": "Missing final approval.",
        }

    if approval.get("approved") is not True:
        return {
            "approved": False,
            "reason": "Final safety approval is not approved.",
        }

    timestamp = approval.get("approval_timestamp_utc")

    if not timestamp:
        return {
            "approved": False,
            "reason": "Approval timestamp is missing.",
        }

    try:
        approved_at = datetime.fromisoformat(
            str(timestamp).replace("Z", "+00:00")
        )

        if approved_at.tzinfo is None:
            return {
                "approved": False,
                "reason": "Approval timestamp has no timezone.",
            }

        approved_at = approved_at.astimezone(timezone.utc)

        age = (
            datetime.now(timezone.utc) - approved_at
        ).total_seconds()

    except (TypeError, ValueError):
        return {
            "approved": False,
            "reason": "Approval timestamp is invalid.",
        }

    if age < 0:
        return {
            "approved": False,
            "reason": "Approval timestamp is in the future.",
        }

    if age > APPROVAL_MAX_AGE_SECONDS:
        return {
            "approved": False,
            "reason": "Final approval has expired.",
            "age_seconds": round(age, 2),
        }

    return {
        "approved": True,
        "age_seconds": round(age, 2),
        "paper_only": True,
    }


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
        return {
            "approved": False,
            "reason": "Invalid opportunity.",
        }

    # Validate scanner signal freshness.
    freshness = validate_signal_freshness(opportunity)

    if freshness.get("approved") is not True:
        return {
            "approved": False,
            "reason": freshness.get(
                "reason",
                "Signal freshness check failed.",
            ),
            "signal_freshness": freshness,
        }

    approval_check = validate_approval_freshness(
        final_approval
    )

    if approval_check.get("approved") is not True:
        return {
            "approved": False,
            "reason": approval_check.get("reason"),
        }

    if not isinstance(market_status, dict):
        return {
            "approved": False,
            "reason": "Missing market status.",
        }

    if market_status.get("session") not in ("REG", "REGULAR"):
        return {
            "approved": False,
            "reason": "Regular session not confirmed.",
        }

    signal = opportunity.get("result", opportunity)

    if not isinstance(signal, dict):
        return {
            "approved": False,
            "reason": "Invalid signal.",
        }

    if str(signal.get("decision", "")).upper() != "LONG":
        return {
            "approved": False,
            "reason": "Only LONG trades are supported.",
        }

    symbol = str(
        signal.get("symbol", "")
    ).strip().upper()

    entry_price = signal.get("price")

    if not symbol or not symbol.isalnum():
        return {
            "approved": False,
            "reason": "Invalid symbol.",
        }

    try:
        entry_price = float(entry_price)

        if entry_price <= 0:
            raise ValueError()

    except (TypeError, ValueError):
        return {
            "approved": False,
            "reason": "Invalid entry price.",
        }

    preflight = run_paper_preflight(
        equity=equity,
        buying_power=buying_power,
        entry_price=entry_price,
        daily_start_equity=daily_start_equity,
        current_equity=current_equity,
        trades_today=trades_today,
        stop_percent=0.01,
    )

    if preflight.get("approved") is not True:
        return {
            "approved": False,
            "reason": preflight.get(
                "reason",
                "Preflight rejected.",
            ),
            "preflight": preflight,
        }

    lock = enforce_daily_loss_lock(
        daily_start_equity,
        current_equity,
    )

    if (
        lock.get("success") is not True
        or lock.get("locked") is True
    ):
        return {
            "approved": False,
            "reason": lock.get(
                "reason",
                "Daily loss lock active.",
            ),
        }

    exit_plan = build_paper_exit_plan(
        entry_price=entry_price,
        side="LONG",
        stop_percent=0.01,
        target_percent=0.02,
    )

    if exit_plan.get("approved") is not True:
        return {
            "approved": False,
            "reason": exit_plan.get(
                "reason",
                "Exit plan rejected.",
            ),
        }

    return {
        "approved": True,
        "symbol": symbol,
        "entry_price": entry_price,
        "approval": final_approval,
        "exit_plan": exit_plan,
        "signal_timestamp": freshness["timestamp_utc"],
        "signal_freshness": freshness,
        "market_is_open": True,
        "daily_start_equity": daily_start_equity,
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
        return {
            "success": False,
            "error": "Invalid prepared trade.",
        }

    if prepared.get("approved") is not True:
        return {
            "success": False,
            "error": "Trade was not approved.",
        }

    if prepared.get("paper_only") is not True:
        return {
            "success": False,
            "error": "Paper-only check failed.",
        }

    # Revalidate the original scanner signal timestamp.
    signal_check = validate_signal_freshness({
        "timestamp": prepared.get("signal_timestamp")
    })

    if signal_check.get("approved") is not True:
        return {
            "success": False,
            "error": signal_check.get(
                "reason",
                "Signal is stale or invalid.",
            ),
            "paper_only": True,
        }

    approval_check = validate_approval_freshness(
        prepared.get("approval")
    )

    if approval_check.get("approved") is not True:
        return {
            "success": False,
            "error": approval_check.get("reason"),
            "paper_only": True,
        }

    exit_plan = prepared.get("exit_plan")

    if not isinstance(exit_plan, dict):
        return {
            "success": False,
            "error": "Missing protective exit plan.",
            "paper_only": True,
        }

    if exit_plan.get("approved") is not True:
        return {
            "success": False,
            "error": "Protective exit plan is not approved.",
            "paper_only": True,
        }

    # Ensure the exit plan belongs to this exact entry price.
    try:
        entry_price = float(prepared["entry_price"])
        exit_entry_price = float(exit_plan["entry_price"])

        if entry_price <= 0 or exit_entry_price != entry_price:
            raise ValueError()

    except (KeyError, TypeError, ValueError):
        return {
            "success": False,
            "error": "Entry price and exit plan do not match.",
            "paper_only": True,
        }

    market_check = validate_current_paper_market()

    if market_check.get("approved") is not True:
        return {
            "success": False,
            "error": market_check.get(
                "reason",
                "Current market validation failed.",
            ),
            "paper_only": True,
        }

    account = get_paper_account_state()

    if account.get("success") is not True:
        return {
            "success": False,
            "error": account.get(
                "error",
                "Account refresh failed.",
            ),
            "paper_only": True,
        }

    daily_lock = enforce_daily_loss_lock(
        account["daily_start_equity"],
        account["current_equity"],
    )

    if (
        daily_lock.get("success") is not True
        or daily_lock.get("locked") is True
    ):
        return {
            "success": False,
            "error": daily_lock.get(
                "reason",
                "Daily loss lock active.",
            ),
            "paper_only": True,
        }

    preflight = run_paper_preflight(
        equity=account["equity"],
        buying_power=account["buying_power"],
        entry_price=entry_price,
        daily_start_equity=account["daily_start_equity"],
        current_equity=account["current_equity"],
        trades_today=account["trades_today"],
        stop_percent=0.01,
    )

    if preflight.get("approved") is not True:
        return {
            "success": False,
            "error": preflight.get(
                "reason",
                "Fresh preflight rejected.",
            ),
            "paper_only": True,
        }

    # Final checks immediately before paper submission.
    signal_check = validate_signal_freshness({
        "timestamp": prepared.get("signal_timestamp")
    })

    if signal_check.get("approved") is not True:
        return {
            "success": False,
            "error": signal_check.get(
                "reason",
                "Signal expired before submission.",
            ),
            "paper_only": True,
        }

    approval_check = validate_approval_freshness(
        prepared.get("approval")
    )

    if approval_check.get("approved") is not True:
        return {
            "success": False,
            "error": approval_check.get("reason"),
            "paper_only": True,
        }

    final_market_check = validate_current_paper_market()

    if final_market_check.get("approved") is not True:
        return {
            "success": False,
            "error": final_market_check.get(
                "reason",
                "Final market validation failed.",
            ),
            "paper_only": True,
        }

    return submit_paper_order(
        symbol=prepared["symbol"],
        quantity=preflight["quantity"],
        approval=prepared["approval"],
        market_is_open=True,
        exit_plan=exit_plan,
    )
