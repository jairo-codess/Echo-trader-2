
from datetime import datetime, timedelta, timezone

from src.paper_signal_guard import validate_signal_freshness
from src.paper_controller import validate_approval_freshness
from src.paper_trade_limits import evaluate_paper_trade_limits
from src.paper_sizing import calculate_paper_quantity
from src.paper_exit_plan import build_paper_exit_plan


def utc_timestamp(offset_seconds=0):
    timestamp = datetime.now(timezone.utc) + timedelta(
        seconds=offset_seconds
    )
    return timestamp.isoformat()


# --------------------------------------------------
# SIGNAL FRESHNESS TESTS
# --------------------------------------------------

def test_fresh_signal_is_approved():
    result = validate_signal_freshness({
        "timestamp": utc_timestamp()
    })

    assert result["approved"] is True


def test_stale_signal_is_rejected():
    result = validate_signal_freshness({
        "timestamp": utc_timestamp(-300)
    })

    assert result["approved"] is False


def test_future_signal_is_rejected():
    result = validate_signal_freshness({
        "timestamp": utc_timestamp(60)
    })

    assert result["approved"] is False


def test_missing_signal_timestamp_is_rejected():
    result = validate_signal_freshness({})

    assert result["approved"] is False


# --------------------------------------------------
# FINAL APPROVAL FRESHNESS TESTS
# --------------------------------------------------

def test_fresh_approval_is_accepted():
    approval = {
        "approved": True,
        "approval_timestamp_utc": utc_timestamp(),
    }

    result = validate_approval_freshness(approval)

    assert result["approved"] is True


def test_expired_approval_is_rejected():
    approval = {
        "approved": True,
        "approval_timestamp_utc": utc_timestamp(-180),
    }

    result = validate_approval_freshness(approval)

    assert result["approved"] is False


def test_unapproved_decision_is_rejected():
    approval = {
        "approved": False,
        "approval_timestamp_utc": utc_timestamp(),
    }

    result = validate_approval_freshness(approval)

    assert result["approved"] is False


# --------------------------------------------------
# DAILY LOSS AND TRADE LIMIT TESTS
# --------------------------------------------------

def test_daily_loss_below_limit_is_allowed():
    result = evaluate_paper_trade_limits(
        daily_start_equity=1000,
        current_equity=990,
        trades_today=1,
    )

    assert result["approved"] is True


def test_daily_loss_at_two_percent_is_blocked():
    result = evaluate_paper_trade_limits(
        daily_start_equity=1000,
        current_equity=980,
        trades_today=1,
    )

    assert result["approved"] is False


def test_daily_trade_limit_is_enforced():
    result = evaluate_paper_trade_limits(
        daily_start_equity=1000,
        current_equity=1000,
        trades_today=5,
    )

    assert result["approved"] is False


# --------------------------------------------------
# POSITION SIZING TESTS
# --------------------------------------------------

def test_valid_position_size_is_calculated():
    result = calculate_paper_quantity(
        equity=1000,
        buying_power=1000,
        entry_price=100,
        stop_percent=0.01,
    )

    assert result["quantity"] > 0
    assert result["position_value"] > 0
    assert result["estimated_risk"] > 0


def test_zero_entry_price_is_rejected():
    result = calculate_paper_quantity(
        equity=1000,
        buying_power=1000,
        entry_price=0,
        stop_percent=0.01,
    )

    assert result["approved"] is False


# --------------------------------------------------
# EXIT PLAN TESTS
# --------------------------------------------------

def test_valid_long_exit_plan_is_approved():
    result = build_paper_exit_plan(
        entry_price=100,
        side="LONG",
        stop_percent=0.01,
        target_percent=0.02,
    )

    assert result["approved"] is True
    assert result["stop_loss_price"] < result["entry_price"]
    assert result["take_profit_price"] > result["entry_price"]
    assert result["paper_only"] is True
    assert result["live_execution"] is False


def test_short_exit_plan_is_rejected():
    result = build_paper_exit_plan(
        entry_price=100,
        side="SHORT",
    )

    assert result["approved"] is False


def test_zero_entry_exit_plan_is_rejected():
    result = build_paper_exit_plan(
        entry_price=0,
        side="LONG",
    )

    assert result["approved"] is False
