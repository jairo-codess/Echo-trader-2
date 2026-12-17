
import math
import uuid

from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce

from src.config import (
    PAPER_MODE,
    ALPACA_API_KEY,
    ALPACA_SECRET_KEY,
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


def get_paper_client():
    if PAPER_MODE is not True:
        raise RuntimeError("Paper mode is not explicitly enabled.")

    if not ALPACA_API_KEY or not ALPACA_SECRET_KEY:
        raise RuntimeError("Alpaca credentials are missing.")

    # Hardwired paper endpoint. Never use a live client here.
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
        raise RuntimeError("Trading is blocked by the broker.")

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

    return True


def submit_paper_order(
    symbol,
    quantity,
    approval,
    market_is_open=False,
):
    """
    Submit one guarded BUY market order to Alpaca paper trading.

    Requires explicit final approval from ECHO.
    Does not support short orders or live execution.
    """

    symbol = str(symbol).strip().upper()
    quantity = _valid_number(quantity)

    if not symbol or not symbol.isalnum():
        return {
            "success": False,
            "error": "Invalid stock symbol.",
            "paper_only": True,
        }

    if quantity is None:
        return {
            "success": False,
            "error": "Invalid order quantity.",
            "paper_only": True,
        }

    if PAPER_MODE is not True:
        return {
            "success": False,
            "error": "Paper mode is not enabled.",
            "paper_only": True,
        }

    if not isinstance(approval, dict):
        return {
            "success": False,
            "error": "Final safety approval is missing.",
            "paper_only": True,
        }

    if approval.get("approved") is not True:
        return {
            "success": False,
            "error": "ECHO safety gate rejected this order.",
            "paper_only": True,
        }

    if market_is_open is not True:
        return {
            "success": False,
            "error": "Regular market session is not confirmed.",
            "paper_only": True,
        }

    try:
        client = get_paper_client()

        account_check = check_paper_account(client)

        if account_check.get("approved") is not True:
            raise RuntimeError("Paper account check failed.")

        check_existing_exposure(client, symbol)

        order = MarketOrderRequest(
            symbol=symbol,
            qty=quantity,
            side=OrderSide.BUY,
            time_in_force=TimeInForce.DAY,
            client_order_id=f"ECHO-{uuid.uuid4().hex[:20]}",
        )

        submitted = client.submit_order(order_data=order)

        return {
            "success": True,
            "symbol": symbol,
            "quantity": quantity,
            "order_id": str(submitted.id),
            "order_status": str(submitted.status),
            "paper_only": True,
            "live_execution": False,
        }

    except Exception as exc:
        return {
            "success": False,
            "error": str(exc),
            "paper_only": True,
            "live_execution": False,
        }
