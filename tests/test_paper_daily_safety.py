
from unittest.mock import patch

from src.paper_daily_lock import enforce_daily_loss_lock


def test_daily_loss_below_two_percent_does_not_activate_lock():
    with patch(
        "src.paper_daily_lock.get_daily_lock_status",
        return_value={"locked": False},
    ), patch(
        "src.paper_daily_lock.activate_daily_lock"
    ) as mock_activate:

        result = enforce_daily_loss_lock(
            starting_equity=1000,
            current_equity=990,
        )

        mock_activate.assert_not_called()
        assert isinstance(result, dict)


def test_daily_loss_at_two_percent_activates_lock():
    with patch(
        "src.paper_daily_lock.get_daily_lock_status",
        return_value={"locked": False},
    ), patch(
        "src.paper_daily_lock.activate_daily_lock"
    ) as mock_activate:

        result = enforce_daily_loss_lock(
            starting_equity=1000,
            current_equity=980,
        )

        mock_activate.assert_called_once()
        assert isinstance(result, dict)


def test_daily_loss_above_two_percent_activates_lock():
    with patch(
        "src.paper_daily_lock.get_daily_lock_status",
        return_value={"locked": False},
    ), patch(
        "src.paper_daily_lock.activate_daily_lock"
    ) as mock_activate:

        result = enforce_daily_loss_lock(
            starting_equity=1000,
            current_equity=970,
        )

        mock_activate.assert_called_once()
        assert isinstance(result, dict)


def test_existing_daily_lock_is_not_ignored():
    with patch(
        "src.paper_daily_lock.get_daily_lock_status",
        return_value={"locked": True},
    ), patch(
        "src.paper_daily_lock.activate_daily_lock"
    ) as mock_activate:

        result = enforce_daily_loss_lock(
            starting_equity=1000,
            current_equity=1000,
        )

        mock_activate.assert_not_called()
        assert isinstance(result, dict)


def test_invalid_zero_starting_equity_fails_safely():
    result = enforce_daily_loss_lock(
        starting_equity=0,
        current_equity=1000,
    )

    assert isinstance(result, dict)
    assert result.get("approved") is False


def test_invalid_negative_equity_fails_safely():
    result = enforce_daily_loss_lock(
        starting_equity=1000,
        current_equity=-100,
    )

    assert isinstance(result, dict)
    assert result.get("approved") is False
