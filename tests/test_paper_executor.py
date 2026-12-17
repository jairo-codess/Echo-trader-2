
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from src.paper_executor import (
    get_paper_client,
    submit_paper_order,
    validate_exit_plan,
)


def valid_approval():
    return {
        "approved": True,
        "paper_only": True,
        "live_execution": False,
    }


def valid_exit_plan():
    return {
        "approved": True,
        "paper_only": True,
        "live_execution": False,
        "symbol_side": "LONG",
        "entry_price": 100.00,
        "stop_loss_price": 99.00,
        "take_profit_price": 102.00,
    }


def valid_asset_check():
    return {
        "approved": True,
        "reason": "Asset approved.",
    }


def make_client():
    client = SimpleNamespace()

    client.get_asset = lambda symbol: SimpleNamespace(
        symbol=symbol,
        tradable=True,
        fractionable=True,
    )

    client.get_account = lambda: SimpleNamespace(
        account_blocked=False,
        trading_blocked=False,
        status="ACTIVE",
    )

    client.get_all_positions = lambda: []

    client.get_orders = lambda filter: []

    client.submit_order = lambda order_data: SimpleNamespace(
        id="paper-order-123",
        status="accepted",
    )

    return client


def test_paper_client_rejects_disabled_paper_mode():
    with patch(
        "src.paper_executor.PAPER_MODE",
        False,
    ):
        with pytest.raises(RuntimeError):
            get_paper_client()


def test_paper_client_rejects_missing_credentials():
    with patch(
        "src.paper_executor.PAPER_MODE",
        True,
    ), patch(
        "src.paper_executor.ALPACA_API_KEY",
        "",
    ), patch(
        "src.paper_executor.ALPACA_SECRET_KEY",
        "",
    ):
        with pytest.raises(RuntimeError):
            get_paper_client()


def test_exit_plan_rejects_unapproved_plan():
    plan = valid_exit_plan()
    plan["approved"] = False

    validated, error = validate_exit_plan(plan)

    assert validated is None
    assert error is not None


def test_exit_plan_rejects_live_execution():
    plan = valid_exit_plan()
    plan["live_execution"] = True

    validated, error = validate_exit_plan(plan)

    assert validated is None
    assert error is not None


def test_exit_plan_rejects_wrong_price_order():
    plan = valid_exit_plan()
    plan["stop_loss_price"] = 101

    validated, error = validate_exit_plan(plan)

    assert validated is None
    assert error is not None


def test_order_rejects_invalid_symbol():
    result = submit_paper_order(
        symbol="AAPL!",
        quantity=1,
        approval=valid_approval(),
        market_is_open=True,
        exit_plan=valid_exit_plan(),
    )

    assert result["success"] is False


def test_order_rejects_invalid_quantity():
    result = submit_paper_order(
        symbol="AAPL",
        quantity=True,
        approval=valid_approval(),
        market_is_open=True,
        exit_plan=valid_exit_plan(),
    )

    assert result["success"] is False


def test_order_rejects_missing_approval():
    result = submit_paper_order(
        symbol="AAPL",
        quantity=1,
        approval=None,
        market_is_open=True,
        exit_plan=valid_exit_plan(),
    )

    assert result["success"] is False


def test_order_rejects_unapproved_order():
    approval = valid_approval()
    approval["approved"] = False

    result = submit_paper_order(
        symbol="AAPL",
        quantity=1,
        approval=approval,
        market_is_open=True,
        exit_plan=valid_exit_plan(),
    )

    assert result["success"] is False


def test_order_rejects_unconfirmed_market():
    result = submit_paper_order(
        symbol="AAPL",
        quantity=1,
        approval=valid_approval(),
        market_is_open=False,
        exit_plan=valid_exit_plan(),
    )

    assert result["success"] is False


def test_order_rejects_missing_exit_plan():
    result = submit_paper_order(
        symbol="AAPL",
        quantity=1,
        approval=valid_approval(),
        market_is_open=True,
        exit_plan=None,
    )

    assert result["success"] is False


def test_order_rejects_existing_position():
    client = make_client()
    client.get_all_positions = lambda: [
        SimpleNamespace(symbol="AAPL")
    ]

    with patch(
        "src.paper_executor.get_paper_client",
        return_value=client,
    ):
        result = submit_paper_order(
            symbol="AAPL",
            quantity=1,
            approval=valid_approval(),
            market_is_open=True,
            exit_plan=valid_exit_plan(),
        )

    assert result["success"] is False
    assert "Existing position" in result["error"]


def test_order_rejects_existing_open_order():
    client = make_client()
    client.get_orders = lambda filter: [
        SimpleNamespace(
            symbol="AAPL",
            status="new",
        )
    ]

    with patch(
        "src.paper_executor.get_paper_client",
        return_value=client,
    ):
        result = submit_paper_order(
            symbol="AAPL",
            quantity=1,
            approval=valid_approval(),
            market_is_open=True,
            exit_plan=valid_exit_plan(),
        )

    assert result["success"] is False
    assert "Pending order" in result["error"]


def test_successful_order_uses_paper_bracket():
    client = make_client()

    with patch(
        "src.paper_executor.get_paper_client",
        return_value=client,
    ), patch(
        "src.paper_executor.validate_paper_asset",
        return_value=valid_asset_check(),
    ), patch(
        "src.paper_trade_ledger.record_paper_order",
        return_value={"saved": True},
        create=True,
    ):
        result = submit_paper_order(
            symbol="AAPL",
            quantity=1,
            approval=valid_approval(),
            market_is_open=True,
            exit_plan=valid_exit_plan(),
        )

    assert result["success"] is True
    assert result["order_type"] == "BRACKET"
    assert result["paper_only"] is True
    assert result["live_execution"] is False


def test_broker_error_fails_safely():
    client = make_client()

    def fail_submission(order_data):
        raise RuntimeError("Simulated broker failure.")

    client.submit_order = fail_submission

    with patch(
        "src.paper_executor.get_paper_client",
        return_value=client,
    ), patch(
        "src.paper_executor.validate_paper_asset",
        return_value=valid_asset_check(),
    ):
        result = submit_paper_order(
            symbol="AAPL",
            quantity=1,
            approval=valid_approval(),
            market_is_open=True,
            exit_plan=valid_exit_plan(),
        )

    assert result["success"] is False
    assert result["paper_only"] is True
    assert result["live_execution"] is False
