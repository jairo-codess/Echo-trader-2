
import math

from src.paper_sizing import calculate_paper_quantity


def test_valid_position_size_is_approved():
    result = calculate_paper_quantity(
        equity=1000,
        buying_power=1000,
        entry_price=100,
        stop_percent=0.01,
    )

    assert result["quantity"] > 0
    assert result["position_value"] > 0
    assert result["estimated_risk"] > 0


def test_position_value_does_not_exceed_ten_percent_equity():
    result = calculate_paper_quantity(
        equity=1000,
        buying_power=1000,
        entry_price=100,
        stop_percent=0.01,
    )

    assert result["position_value"] <= 100


def test_estimated_risk_does_not_exceed_half_percent_equity():
    result = calculate_paper_quantity(
        equity=1000,
        buying_power=1000,
        entry_price=100,
        stop_percent=0.01,
    )

    assert result["estimated_risk"] <= 5


def test_buying_power_limits_position_size():
    result = calculate_paper_quantity(
        equity=1000,
        buying_power=20,
        entry_price=100,
        stop_percent=0.01,
    )

    assert result["position_value"] <= 20


def test_zero_equity_is_rejected():
    result = calculate_paper_quantity(
        equity=0,
        buying_power=1000,
        entry_price=100,
        stop_percent=0.01,
    )

    assert result["approved"] is False


def test_negative_buying_power_is_rejected():
    result = calculate_paper_quantity(
        equity=1000,
        buying_power=-100,
        entry_price=100,
        stop_percent=0.01,
    )

    assert result["approved"] is False


def test_zero_entry_price_is_rejected():
    result = calculate_paper_quantity(
        equity=1000,
        buying_power=1000,
        entry_price=0,
        stop_percent=0.01,
    )

    assert result["approved"] is False


def test_negative_stop_percent_is_rejected():
    result = calculate_paper_quantity(
        equity=1000,
        buying_power=1000,
        entry_price=100,
        stop_percent=-0.01,
    )

    assert result["approved"] is False


def test_nan_entry_price_is_rejected():
    result = calculate_paper_quantity(
        equity=1000,
        buying_power=1000,
        entry_price=float("nan"),
        stop_percent=0.01,
    )

    assert result["approved"] is False


def test_infinite_equity_is_rejected():
    result = calculate_paper_quantity(
        equity=float("inf"),
        buying_power=1000,
        entry_price=100,
        stop_percent=0.01,
    )

    assert result["approved"] is False


def test_boolean_equity_is_rejected():
    result = calculate_paper_quantity(
        equity=True,
        buying_power=1000,
        entry_price=100,
        stop_percent=0.01,
    )

    assert result["approved"] is False
