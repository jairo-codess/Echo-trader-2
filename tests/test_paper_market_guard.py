
from unittest.mock import patch

from src.paper_market_guard import validate_current_paper_market


def test_regular_market_session_is_approved():
    with patch(
        "src.paper_market_guard.get_market_status",
        return_value={"session": "REG"},
    ):
        result = validate_current_paper_market()

    assert result["approved"] is True
    assert result["paper_only"] is True
    assert result["live_execution"] is False


def test_regular_session_long_name_is_approved():
    with patch(
        "src.paper_market_guard.get_market_status",
        return_value={"session": "REGULAR"},
    ):
        result = validate_current_paper_market()

    assert result["approved"] is True


def test_market_closed_is_rejected():
    with patch(
        "src.paper_market_guard.get_market_status",
        return_value={"session": "CLOSED"},
    ):
        result = validate_current_paper_market()

    assert result["approved"] is False


def test_pre_market_is_rejected():
    with patch(
        "src.paper_market_guard.get_market_status",
        return_value={"session": "PRE"},
    ):
        result = validate_current_paper_market()

    assert result["approved"] is False


def test_after_hours_is_rejected():
    with patch(
        "src.paper_market_guard.get_market_status",
        return_value={"session": "AFTER"},
    ):
        result = validate_current_paper_market()

    assert result["approved"] is False


def test_missing_market_status_is_rejected():
    with patch(
        "src.paper_market_guard.get_market_status",
        return_value=None,
    ):
        result = validate_current_paper_market()

    assert result["approved"] is False


def test_market_status_exception_fails_closed():
    with patch(
        "src.paper_market_guard.get_market_status",
        side_effect=RuntimeError("Market data unavailable"),
    ):
        result = validate_current_paper_market()

    assert result["approved"] is False
    assert result["live_execution"] is False
