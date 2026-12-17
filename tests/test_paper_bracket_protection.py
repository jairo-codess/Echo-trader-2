
from types import SimpleNamespace
from unittest.mock import patch

from src.paper_bracket_verifier import verify_paper_bracket
from src.paper_fill_manager import inspect_filled_paper_order


def make_order(
    order_class="bracket",
    status="filled",
    filled_qty="1",
    filled_avg_price="100.00",
    legs=None,
):
    return SimpleNamespace(
        id="test-order-123",
        order_class=order_class,
        status=status,
        filled_qty=filled_qty,
        filled_avg_price=filled_avg_price,
        legs=legs or [],
    )


def make_leg(
    order_type,
    side="sell",
    stop_price=None,
    limit_price=None,
):
    return SimpleNamespace(
        type=order_type,
        side=side,
        stop_price=stop_price,
        limit_price=limit_price,
    )


def test_bracket_with_two_exit_legs_is_detected():
    order = make_order(
        legs=[
            make_leg("stop", stop_price="99.00"),
            make_leg("limit", limit_price="102.00"),
        ]
    )

    with patch(
        "src.paper_bracket_verifier.get_paper_client"
    ) as mock_client:

        mock_client.return_value.get_order_by_id.return_value = order

        result = verify_paper_bracket("test-order-123")

    assert result["verified"] is True
    assert result["stop_found"] is True
    assert result["target_found"] is True


def test_missing_bracket_legs_are_not_verified():
    order = make_order(legs=[])

    with patch(
        "src.paper_bracket_verifier.get_paper_client"
    ) as mock_client:

        mock_client.return_value.get_order_by_id.return_value = order

        result = verify_paper_bracket("test-order-123")

    assert result["verified"] is False


def test_non_bracket_order_is_rejected():
    order = make_order(
        order_class="simple",
        legs=[
            make_leg("stop", stop_price="99.00"),
            make_leg("limit", limit_price="102.00"),
        ],
    )

    with patch(
        "src.paper_bracket_verifier.get_paper_client"
    ) as mock_client:

        mock_client.return_value.get_order_by_id.return_value = order

        result = verify_paper_bracket("test-order-123")

    assert result["verified"] is False


def test_wrong_exit_sides_are_not_verified():
    order = make_order(
        legs=[
            make_leg("stop", side="buy", stop_price="99.00"),
            make_leg("limit", side="buy", limit_price="102.00"),
        ]
    )

    with patch(
        "src.paper_bracket_verifier.get_paper_client"
    ) as mock_client:

        mock_client.return_value.get_order_by_id.return_value = order

        result = verify_paper_bracket("test-order-123")

    assert result["verified"] is False


def test_filled_order_with_correct_protection_prices():
    order = make_order(
        legs=[
            make_leg("stop", stop_price="99.00"),
            make_leg("limit", limit_price="102.00"),
        ]
    )

    with patch(
        "src.paper_fill_manager.get_paper_client"
    ) as mock_client:

        mock_client.return_value.get_order_by_id.return_value = order

        result = inspect_filled_paper_order("test-order-123")

    assert result["protection_verified"] is True
    assert result["stop_matches"] is True
    assert result["target_matches"] is True


def test_filled_order_with_wrong_stop_is_not_protected():
    order = make_order(
        legs=[
            make_leg("stop", stop_price="95.00"),
            make_leg("limit", limit_price="102.00"),
        ]
    )

    with patch(
        "src.paper_fill_manager.get_paper_client"
    ) as mock_client:

        mock_client.return_value.get_order_by_id.return_value = order

        result = inspect_filled_paper_order("test-order-123")

    assert result["protection_verified"] is False
    assert result["stop_matches"] is False


def test_filled_order_with_wrong_target_is_not_protected():
    order = make_order(
        legs=[
            make_leg("stop", stop_price="99.00"),
            make_leg("limit", limit_price="105.00"),
        ]
    )

    with patch(
        "src.paper_fill_manager.get_paper_client"
    ) as mock_client:

        mock_client.return_value.get_order_by_id.return_value = order

        result = inspect_filled_paper_order("test-order-123")

    assert result["protection_verified"] is False
    assert result["target_matches"] is False


def test_unfilled_order_is_not_considered_protected():
    order = make_order(
        status="new",
        filled_qty="0",
        filled_avg_price=None,
        legs=[
            make_leg("stop", stop_price="99.00"),
            make_leg("limit", limit_price="102.00"),
        ],
    )

    with patch(
        "src.paper_fill_manager.get_paper_client"
    ) as mock_client:

        mock_client.return_value.get_order_by_id.return_value = order

        result = inspect_filled_paper_order("test-order-123")

    assert result["protection_verified"] is False
