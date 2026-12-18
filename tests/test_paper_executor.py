from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from src.paper_executor import submit_paper_order, validate_exit_plan


@pytest.fixture(autouse=True)
def approved_market_guard(monkeypatch):
    monkeypatch.setattr(
        "src.paper_executor.validate_current_paper_market",
        lambda: {
            "approved": True,
            "session": "REGULAR",
            "paper_only": True,
            "live_execution": False,
        },
    )


def valid_approval():
    return {
        "approved": True,
        "paper_only": True,
        "live_execution": False,
        "approval_timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


def valid_exit_plan():
    return {
        "approved": True,
        "paper_only": True,
        "live_execution": False,
        "symbol_side": "LONG",
        "entry_price": 100.0,
        "stop_loss_price": 98.0,
        "take_profit_price": 104.0,
    }


def make_client():
    client = MagicMock()

    client.get_account.return_value = SimpleNamespace(
        status="ACTIVE",
        trading_blocked=False,
        account_blocked=False,
        equity="10000",
        buying_power="10000",
    )

    client.get_all_positions.return_value = []
    client.get_orders.return_value = []

    client.get_asset.return_value = SimpleNamespace(
        symbol="AAPL",
        status="active",
        tradable=True,
    )

    client.submit_order.return_value = SimpleNamespace(
        id="broker-order-123",
        status="accepted",
    )

    return client


def mock_submission_guard():
    return (
        patch(
            "src.paper_executor.reserve_paper_submission",
            return_value={
                "reserved": True,
                "duplicate": False,
            },
        ),
        patch(
            "src.paper_executor.update_paper_submission",
            return_value={"updated": True},
        ),
    )


def test_exit_plan_rejects_missing_plan():
    result, error = validate_exit_plan(None)

    assert result is None
    assert error


def test_exit_plan_rejects_invalid_prices():
    result, error = validate_exit_plan({
        "approved": True,
        "paper_only": True,
        "live_execution": False,
        "symbol_side": "LONG",
        "entry_price": 100,
        "stop_loss_price": 105,
        "take_profit_price": 104,
    })

    assert result is None
    assert error


def test_order_rejects_missing_symbol():
    result = submit_paper_order(
        symbol="",
        quantity=1,
        approval=valid_approval(),
        market_is_open=True,
        exit_plan=valid_exit_plan(),
    )

    assert result["success"] is False


def test_order_rejects_invalid_quantity():
    result = submit_paper_order(
        symbol="AAPL",
        quantity=0,
        approval=valid_approval(),
        market_is_open=True,
        exit_plan=valid_exit_plan(),
    )

    assert result["success"] is False


def test_order_rejects_unapproved_trade():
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


def test_order_rejects_missing_approval_timestamp():
    approval = valid_approval()
    approval.pop("approval_timestamp_utc")

    result = submit_paper_order(
        symbol="AAPL",
        quantity=1,
        approval=approval,
        market_is_open=True,
        exit_plan=valid_exit_plan(),
    )

    assert result["success"] is False


def test_order_rejects_market_guard_failure(monkeypatch):
    monkeypatch.setattr(
        "src.paper_executor.validate_current_paper_market",
        lambda: {
            "approved": False,
            "reason": "Regular market session is not active.",
            "paper_only": True,
            "live_execution": False,
        },
    )

    client = make_client()
    reserve_patch, update_patch = mock_submission_guard()

    with (
        patch("src.paper_executor.get_paper_client", return_value=client),
        reserve_patch,
        update_patch,
    ):
        result = submit_paper_order(
            symbol="AAPL",
            quantity=1,
            approval=valid_approval(),
            market_is_open=True,
            exit_plan=valid_exit_plan(),
        )

    assert result["success"] is False
    assert "Regular market session is not active" in result["error"]
    client.submit_order.assert_not_called()


def test_order_rejects_closed_market():
    result = submit_paper_order(
        symbol="AAPL",
        quantity=1,
        approval=valid_approval(),
        market_is_open=False,
        exit_plan=valid_exit_plan(),
    )

    assert result["success"] is False


def test_order_rejects_non_paper_approval():
    approval = valid_approval()
    approval["paper_only"] = False

    result = submit_paper_order(
        symbol="AAPL",
        quantity=1,
        approval=approval,
        market_is_open=True,
        exit_plan=valid_exit_plan(),
    )

    assert result["success"] is False


def test_duplicate_submission_is_rejected():
    client = make_client()

    with (
        patch("src.paper_executor.get_paper_client", return_value=client),
        patch(
            "src.paper_executor.reserve_paper_submission",
            return_value={
                "reserved": False,
                "duplicate": True,
                "state": "SUBMITTED",
                "broker_order_id": "existing-order",
            },
        ),
        patch("src.paper_executor.update_paper_submission") as update,
    ):
        result = submit_paper_order(
            symbol="AAPL",
            quantity=1,
            approval=valid_approval(),
            market_is_open=True,
            exit_plan=valid_exit_plan(),
        )

    assert result["success"] is False
    client.submit_order.assert_not_called()
    update.assert_not_called()


def test_broker_error_marks_submission_unknown():
    client = make_client()
    client.submit_order.side_effect = TimeoutError("Broker timeout")

    reserve_patch, update_patch = mock_submission_guard()

    with (
        patch("src.paper_executor.get_paper_client", return_value=client),
        patch("src.paper_executor.validate_paper_asset", return_value={"approved": True}),
        reserve_patch,
        update_patch as update,
    ):
        result = submit_paper_order(
            symbol="AAPL",
            quantity=1,
            approval=valid_approval(),
            market_is_open=True,
            exit_plan=valid_exit_plan(),
        )

    assert result["success"] is False
    assert result["manual_reconciliation_required"] is True
    assert result["submission_state"] == "UNKNOWN"
    update.assert_called_once()
    assert update.call_args.kwargs["state"] == "UNKNOWN"
    assert update.call_args.kwargs["error"] == "Broker timeout"


def test_order_rejects_existing_position():
    client = make_client()
    client.get_all_positions.return_value = [
        SimpleNamespace(symbol="AAPL", qty="1")
    ]

    reserve_patch, update_patch = mock_submission_guard()

    with (
        patch("src.paper_executor.get_paper_client", return_value=client),
        patch("src.paper_executor.validate_paper_asset", return_value={"approved": True}),
        reserve_patch,
        update_patch,
    ):
        result = submit_paper_order(
            symbol="AAPL",
            quantity=1,
            approval=valid_approval(),
            market_is_open=True,
            exit_plan=valid_exit_plan(),
        )

    assert result["success"] is False
    client.submit_order.assert_not_called()


def test_order_rejects_existing_open_order():
    client = make_client()
    client.get_orders.return_value = [
        SimpleNamespace(
            symbol="AAPL",
            status="accepted",
        )
    ]

    reserve_patch, update_patch = mock_submission_guard()

    with (
        patch("src.paper_executor.get_paper_client", return_value=client),
        patch("src.paper_executor.validate_paper_asset", return_value={"approved": True}),
        reserve_patch,
        update_patch,
    ):
        result = submit_paper_order(
            symbol="AAPL",
            quantity=1,
            approval=valid_approval(),
            market_is_open=True,
            exit_plan=valid_exit_plan(),
        )

    assert result["success"] is False
    client.submit_order.assert_not_called()
