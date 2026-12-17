
from types import SimpleNamespace
from unittest.mock import Mock

from src.paper_asset_guard import validate_paper_asset


def make_client(
    tradable=True,
    status="active",
    fractionable=True,
):
    client = Mock()

    client.get_asset.return_value = SimpleNamespace(
        tradable=tradable,
        status=status,
        fractionable=fractionable,
    )

    return client


def test_valid_tradable_asset_is_approved():
    client = make_client()

    result = validate_paper_asset(
        client,
        "AAPL",
        1,
    )

    assert result["approved"] is True
    client.get_asset.assert_called_once_with("AAPL")


def test_non_tradable_asset_is_rejected():
    client = make_client(tradable=False)

    result = validate_paper_asset(
        client,
        "AAPL",
        1,
    )

    assert result["approved"] is False


def test_inactive_asset_is_rejected():
    client = make_client(status="inactive")

    result = validate_paper_asset(
        client,
        "AAPL",
        1,
    )

    assert result["approved"] is False


def test_fractional_quantity_requires_fractionable_asset():
    client = make_client(fractionable=False)

    result = validate_paper_asset(
        client,
        "AAPL",
        0.5,
    )

    assert result["approved"] is False


def test_fractional_quantity_is_allowed_when_supported():
    client = make_client(fractionable=True)

    result = validate_paper_asset(
        client,
        "AAPL",
        0.5,
    )

    assert result["approved"] is True
    assert result["fractional_quantity"] is True


def test_whole_share_quantity_is_not_fractional():
    client = make_client()

    result = validate_paper_asset(
        client,
        "AAPL",
        2,
    )

    assert result["approved"] is True
    assert result["fractional_quantity"] is False


def test_zero_quantity_is_rejected():
    client = make_client()

    result = validate_paper_asset(
        client,
        "AAPL",
        0,
    )

    assert result["approved"] is False
    client.get_asset.assert_not_called()


def test_negative_quantity_is_rejected():
    client = make_client()

    result = validate_paper_asset(
        client,
        "AAPL",
        -1,
    )

    assert result["approved"] is False
    client.get_asset.assert_not_called()


def test_invalid_symbol_is_rejected():
    client = make_client()

    result = validate_paper_asset(
        client,
        "AAPL!",
        1,
    )

    assert result["approved"] is False
    client.get_asset.assert_not_called()


def test_boolean_quantity_is_rejected():
    client = make_client()

    result = validate_paper_asset(
        client,
        "AAPL",
        True,
    )

    assert result["approved"] is False
    client.get_asset.assert_not_called()
