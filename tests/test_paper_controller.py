
from datetime import datetime, timedelta, timezone
from unittest.mock import patch


def utc_timestamp(offset_seconds=0):
    timestamp = datetime.now(timezone.utc) + timedelta(
        seconds=offset_seconds
    )
    return timestamp.isoformat()


def valid_prepared_trade():
    return {
        "approved": True,
        "paper_only": True,
        "symbol": "AAPL",
        "entry_price": 100.0,
        "signal_timestamp": utc_timestamp(),
        "approval": {
            "approved": True,
            "approval_timestamp_utc": utc_timestamp(),
        },
        "exit_plan": {
            "approved": True,
            "entry_price": 100.0,
            "stop_loss_price": 99.0,
            "take_profit_price": 102.0,
            "paper_only": True,
            "live_execution": False,
        },
        "market_is_open": True,
        "daily_start_equity": 1000.0,
        "order_submitted": False,
    }


# --------------------------------------------------
# MANUAL CONFIRMATION TESTS
# --------------------------------------------------

def test_execution_rejected_without_manual_confirmation():
    from src.paper_controller import execute_prepared_paper_trade

    prepared = valid_prepared_trade()

    result = execute_prepared_paper_trade(
        prepared,
        manual_confirmed=False,
    )

    assert result["success"] is False
    assert result.get("order_submitted") is not True


def test_execution_rejected_when_prepared_trade_is_missing():
    from src.paper_controller import execute_prepared_paper_trade

    result = execute_prepared_paper_trade(
        None,
        manual_confirmed=True,
    )

    assert result["success"] is False


# --------------------------------------------------
# PREPARED TRADE VALIDATION TESTS
# --------------------------------------------------

def test_execution_rejects_unapproved_trade():
    from src.paper_controller import execute_prepared_paper_trade

    prepared = valid_prepared_trade()
    prepared["approved"] = False

    result = execute_prepared_paper_trade(
        prepared,
        manual_confirmed=True,
    )

    assert result["success"] is False


def test_execution_rejects_non_paper_trade():
    from src.paper_controller import execute_prepared_paper_trade

    prepared = valid_prepared_trade()
    prepared["paper_only"] = False

    result = execute_prepared_paper_trade(
        prepared,
        manual_confirmed=True,
    )

    assert result["success"] is False


def test_execution_rejects_mismatched_exit_plan():
    from src.paper_controller import execute_prepared_paper_trade

    prepared = valid_prepared_trade()
    prepared["exit_plan"]["entry_price"] = 105.0

    result = execute_prepared_paper_trade(
        prepared,
        manual_confirmed=True,
    )

    assert result["success"] is False


# --------------------------------------------------
# BROKER SUBMISSION PROTECTION
# --------------------------------------------------

def test_rejected_trade_never_submits_order():
    from src.paper_controller import execute_prepared_paper_trade

    prepared = valid_prepared_trade()
    prepared["approved"] = False

    with patch(
        "src.paper_controller.submit_paper_order"
    ) as mock_submit:

        result = execute_prepared_paper_trade(
            prepared,
            manual_confirmed=True,
        )

        assert result["success"] is False
        mock_submit.assert_not_called()


def test_missing_manual_confirmation_never_submits_order():
    from src.paper_controller import execute_prepared_paper_trade

    prepared = valid_prepared_trade()

    with patch(
        "src.paper_controller.submit_paper_order"
    ) as mock_submit:

        result = execute_prepared_trade = execute_prepared_paper_trade(
            prepared,
            manual_confirmed=False,
        )

        assert result["success"] is False
        mock_submit.assert_not_called()
