
from src.paper_trade_limits import evaluate_paper_trade_limits


def test_trade_within_limits_is_approved():
    result = evaluate_paper_trade_limits(
        daily_start_equity=1000,
        current_equity=995,
        trades_today=1,
    )

    assert result["approved"] is True


def test_exactly_two_percent_loss_is_blocked():
    result = evaluate_paper_trade_limits(
        daily_start_equity=1000,
        current_equity=980,
        trades_today=1,
    )

    assert result["approved"] is False


def test_loss_greater_than_two_percent_is_blocked():
    result = evaluate_paper_trade_limits(
        daily_start_equity=1000,
        current_equity=970,
        trades_today=1,
    )

    assert result["approved"] is False


def test_five_trades_reaches_daily_trade_limit():
    result = evaluate_paper_trade_limits(
        daily_start_equity=1000,
        current_equity=1000,
        trades_today=5,
    )

    assert result["approved"] is False


def test_trade_count_above_limit_is_blocked():
    result = evaluate_paper_trade_limits(
        daily_start_equity=1000,
        current_equity=1000,
        trades_today=6,
    )

    assert result["approved"] is False


def test_negative_trade_count_is_rejected():
    result = evaluate_paper_trade_limits(
        daily_start_equity=1000,
        current_equity=1000,
        trades_today=-1,
    )

    assert result["approved"] is False


def test_zero_starting_equity_is_rejected():
    result = evaluate_paper_trade_limits(
        daily_start_equity=0,
        current_equity=1000,
        trades_today=0,
    )

    assert result["approved"] is False


def test_negative_current_equity_is_rejected():
    result = evaluate_paper_trade_limits(
        daily_start_equity=1000,
        current_equity=-100,
        trades_today=0,
    )

    assert result["approved"] is False


def test_boolean_equity_is_rejected():
    result = evaluate_paper_trade_limits(
        daily_start_equity=True,
        current_equity=1000,
        trades_today=0,
    )

    assert result["approved"] is False
