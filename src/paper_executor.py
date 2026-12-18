
import hashlib
import math

from alpaca.trading.client import TradingClient
from alpaca.trading.requests import (
    MarketOrderRequest,
    GetOrdersRequest,
    TakeProfitRequest,
    StopLossRequest,
)
from alpaca.trading.enums import (
    OrderSide,
    TimeInForce,
    QueryOrderStatus,
    OrderClass,
)

from src.config import (
    PAPER_MODE,
    ALPACA_API_KEY,
    ALPACA_SECRET_KEY,
)
from src.paper_asset_guard import validate_paper_asset
from src.paper_market_guard import validate_current_paper_market
from src.paper_trade_ledger import (
    reserve_paper_submission,
    update_paper_submission,
)


def _valid_number(value):
    if isinstance(value, bool):
        return None

    try:
        number = float(value)
        if math.isfinite(number) and number > 0:
            return number
    except (TypeError, ValueError):
        pass

    return None


def _submission_id(symbol, quantity, approval, exit_plan):
    approval_timestamp = str(
        approval.get("approval_timestamp_utc", "")
    ).strip()

    if not approval_timestamp:
        raise ValueError("Approval timestamp is required for duplicate protection.")

    identity = "|".join([
        symbol,
        str(quantity),
        approval_timestamp,
        str(exit_plan["entry_price"]),
        str(exit_plan["stop_loss_price"]),
        str(exit_plan["take_profit_price"]),
    ])

    digest = hashlib.sha256(
        identity.encode("utf-8")
    ).hexdigest()[:24]

    return f"ECHO-{symbol}-{digest}"


def _update_submission(client_order_id, state, broker_order_id=None, error=None):
    try:
        return update_paper_submission(
            client_order_id=client_order_id,
            state=state,
            broker_order_id=broker_order_id,
            error=error,
        )
    except Exception as exc:
        return {
            "updated": False,
            "error": str(exc),
        }


def get_paper_client():
    if PAPER_MODE is not True:
        raise RuntimeError("Paper mode is not explicitly enabled.")

    if not ALPACA_API_KEY or not ALPACA_SECRET_KEY:
        raise RuntimeError("Alpaca credentials are missing.")

    return TradingClient(
        ALPACA_API_KEY,
        ALPACA_SECRET_KEY,
        paper=True,
    )


def check_paper_account(client):
    account = client.get_account()

    if getattr(account, "account_blocked", False):
        raise RuntimeError("Broker account is blocked.")

    if getattr(account, "trading_blocked", False):
        raise RuntimeError("Broker trading is blocked.")

    return {
        "approved": True,
        "status": str(account.status),
        "paper_only": True,
    }


def check_existing_exposure(client, symbol):
    positions = client.get_all_positions()

    for position in positions:
        if position.symbol.upper() == symbol.upper():
            raise RuntimeError(
                f"Existing position detected in {symbol}."
            )

    request = GetOrdersRequest(
        status=QueryOrderStatus.OPEN,
    )

    open_orders = client.get_orders(filter=request)

    for order in open_orders:
        if (
            order.symbol.upper() == symbol.upper()
            and str(order.status).lower()
            not in ("canceled", "rejected", "expired")
        ):
            raise RuntimeError(
                f"Pending order already exists for {symbol}."
            )

    return True


def validate_exit_plan(exit_plan):
    if not isinstance(exit_plan, dict):
        return None, "Missing protective exit plan."

    if exit_plan.get("approved") is not True:
        return None, "Protective exit plan was not approved."

    if exit_plan.get("paper_only") is not True:
        return None, "Exit plan is not marked paper-only."

    if exit_plan.get("live_execution") is not False:
        return None, "Live execution flag must be explicitly false."

    if exit_plan.get("symbol_side") != "LONG":
        return None, "Only LONG exit plans are supported."

    entry = _valid_number(exit_plan.get("entry_price"))
    stop = _valid_number(exit_plan.get("stop_loss_price"))
    target = _valid_number(exit_plan.get("take_profit_price"))

    if entry is None or stop is None or target is None:
        return None, "Invalid protective exit prices."

    if not (stop < entry < target):
        return None, "Protective exit prices are incorrectly ordered."

    return {
        "entry_price": entry,
        "stop_loss_price": stop,
        "take_profit_price": target,
    }, None


def submit_paper_order(
    symbol,
    quantity,
    approval,
    market_is_open=False,
    exit_plan=None,
):
    symbol = str(symbol).strip().upper()
    quantity = _valid_number(quantity)

    if not symbol or not symbol.isalnum():
        return {
            "success": False,
            "error": "Invalid stock symbol.",
            "paper_only": True,
            "live_execution": False,
        }

    if quantity is None:
        return {
            "success": False,
            "error": "Invalid quantity.",
            "paper_only": True,
            "live_execution": False,
        }

    if PAPER_MODE is not True:
        return {
            "success": False,
            "error": "Paper mode is disabled.",
            "paper_only": True,
            "live_execution": False,
        }

    if not isinstance(approval, dict):
        return {
            "success": False,
            "error": "Missing final approval.",
            "paper_only": True,
            "live_execution": False,
        }

    if approval.get("approved") is not True:
        return {
            "success": False,
            "error": "Final safety gate rejected order.",
            "paper_only": True,
            "live_execution": False,
        }

    if market_is_open is not True:
        return {
            "success": False,
            "error": "Market session not confirmed.",
            "paper_only": True,
            "live_execution": False,
        }

    validated_plan, plan_error = validate_exit_plan(exit_plan)

    if plan_error:
        return {
            "success": False,
            "error": plan_error,
            "paper_only": True,
            "live_execution": False,
        }

    try:
        client_order_id = _submission_id(
            symbol,
            quantity,
            approval,
            validated_plan,
        )
    except Exception as exc:
        return {
            "success": False,
            "error": str(exc),
            "paper_only": True,
            "live_execution": False,
        }

    # Reserve this exact trade before contacting the broker.
    reservation = reserve_paper_submission(
        client_order_id=client_order_id,
        symbol=symbol,
        side="BUY",
        quantity=quantity,
    )

    if reservation.get("reserved") is not True:
        return {
            "success": False,
            "error": reservation.get(
                "reason",
                "Submission reservation failed.",
            ),
            "duplicate": reservation.get("duplicate", False),
            "submission_state": reservation.get("state"),
            "client_order_id": client_order_id,
            "paper_only": True,
            "live_execution": False,
        }

    # Re-check the authoritative market session immediately before
    # broker preparation. The caller-supplied boolean is not sufficient.
    try:
        market_check = validate_current_paper_market()
        if (
            not isinstance(market_check, dict)
            or market_check.get("approved") is not True
            or market_check.get("paper_only") is not True
            or market_check.get("live_execution") is not False
        ):
            reason = (
                market_check.get("reason", "Current market session is not approved.")
                if isinstance(market_check, dict)
                else "Current market validation returned an invalid response."
            )
            raise RuntimeError(reason)

        client = get_paper_client()

        asset_check = validate_paper_asset(
            client,
            symbol,
            quantity,
        )

        if asset_check.get("approved") is not True:
            raise RuntimeError(
                asset_check.get(
                    "reason",
                    "Asset validation failed.",
                )
            )

        check_paper_account(client)
        check_existing_exposure(client, symbol)

        order_request = MarketOrderRequest(
            symbol=symbol,
            qty=quantity,
            side=OrderSide.BUY,
            time_in_force=TimeInForce.DAY,
            order_class=OrderClass.BRACKET,
            take_profit=TakeProfitRequest(
                limit_price=round(
                    validated_plan["take_profit_price"],
                    2,
                )
            ),
            stop_loss=StopLossRequest(
                stop_price=round(
                    validated_plan["stop_loss_price"],
                    2,
                )
            ),
            client_order_id=client_order_id,
        )

    except Exception as exc:
        _update_submission(
            client_order_id,
            "REJECTED",
            error=str(exc),
        )

        return {
            "success": False,
            "error": str(exc),
            "client_order_id": client_order_id,
            "submission_state": "REJECTED",
            "paper_only": True,
            "live_execution": False,
        }

    # A broker exception can mean the order was received but the
    # response was lost. Never automatically retry an unknown result.
    try:
        submitted = client.submit_order(
            order_data=order_request
        )

    except Exception as exc:
        _update_submission(
            client_order_id,
            "UNKNOWN",
            error=str(exc),
        )

        return {
            "success": False,
            "error": (
                "Broker submission result is unknown. "
                "Do not retry until the broker order is reconciled. "
                f"Details: {exc}"
            ),
            "client_order_id": client_order_id,
            "submission_state": "UNKNOWN",
            "paper_only": True,
            "live_execution": False,
            "manual_reconciliation_required": True,
        }

    broker_order_id = getattr(submitted, "id", None)

    if not broker_order_id:
        _update_submission(
            client_order_id,
            "UNKNOWN",
            error="Broker response did not contain an order ID.",
        )

        return {
            "success": False,
            "error": "Broker response is incomplete. Reconciliation required.",
            "client_order_id": client_order_id,
            "submission_state": "UNKNOWN",
            "paper_only": True,
            "live_execution": False,
            "manual_reconciliation_required": True,
        }

    broker_order_id = str(broker_order_id)

    guard_update = _update_submission(
        client_order_id,
        "SUBMITTED",
        broker_order_id=broker_order_id,
    )

    result = {
        "success": True,
        "symbol": symbol,
        "quantity": quantity,
        "side": "BUY",
        "order_id": broker_order_id,
        "client_order_id": client_order_id,
        "order_status": str(
            getattr(submitted, "status", "UNKNOWN")
        ),
        "order_type": "BRACKET",
        "stop_loss_price": validated_plan["stop_loss_price"],
        "take_profit_price": validated_plan["take_profit_price"],
        "submission_state": "SUBMITTED",
        "paper_only": True,
        "live_execution": False,
        "ledger_saved": False,
    }

    if guard_update.get("updated") is not True:
        result["guard_warning"] = (
            "Broker accepted the order, but submission state "
            "could not be updated. Do not retry."
        )

    try:
        from src.paper_trade_ledger import record_paper_order

        ledger_result = record_paper_order(result)

        result["ledger_saved"] = (
            isinstance(ledger_result, dict)
            and ledger_result.get("saved") is True
        )

        if not result["ledger_saved"]:
            result["ledger_warning"] = (
                "Order submitted, but ledger confirmation failed."
            )

    except Exception as exc:
        result["ledger_warning"] = str(exc)

    return result
