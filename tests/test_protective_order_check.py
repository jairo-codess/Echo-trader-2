
# tests/test_protective_order_check.py

import unittest

from src.protective_order_check import verify_protective_stops


class TestProtectiveOrderCheck(unittest.TestCase):

    def test_matching_long_position_stop(self):
        positions = [
            {"symbol": "AAPL", "qty": "10", "side": "long"}
        ]

        orders = [
            {
                "symbol": "AAPL",
                "qty": "10",
                "side": "sell",
                "type": "stop",
                "stop_price": "190",
            }
        ]

        result = verify_protective_stops(positions, orders)

        self.assertTrue(result["approved"])
        self.assertEqual(result["positions_protected"], 1)

    def test_missing_stop_is_rejected(self):
        positions = [
            {"symbol": "AAPL", "qty": "10", "side": "long"}
        ]

        result = verify_protective_stops(positions, [])

        self.assertFalse(result["approved"])

    def test_insufficient_stop_quantity_is_rejected(self):
        positions = [
            {"symbol": "AAPL", "qty": "10", "side": "long"}
        ]

        orders = [
            {
                "symbol": "AAPL",
                "qty": "5",
                "side": "sell",
                "type": "stop",
                "stop_price": "190",
            }
        ]

        result = verify_protective_stops(positions, orders)

        self.assertFalse(result["approved"])

    def test_wrong_side_stop_is_rejected(self):
        positions = [
            {"symbol": "AAPL", "qty": "10", "side": "long"}
        ]

        orders = [
            {
                "symbol": "AAPL",
                "qty": "10",
                "side": "buy",
                "type": "stop",
                "stop_price": "190",
            }
        ]

        result = verify_protective_stops(positions, orders)

        self.assertFalse(result["approved"])

    def test_short_position_requires_buy_stop(self):
        positions = [
            {"symbol": "TSLA", "qty": "4", "side": "short"}
        ]

        orders = [
            {
                "symbol": "TSLA",
                "qty": "4",
                "side": "buy",
                "type": "stop",
                "stop_price": "300",
            }
        ]

        result = verify_protective_stops(positions, orders)

        self.assertTrue(result["approved"])

    def test_no_positions(self):
        result = verify_protective_stops([], [])

        self.assertTrue(result["approved"])
        self.assertEqual(result["status"], "NO OPEN POSITIONS")

    def test_invalid_stop_price_is_rejected(self):
        positions = [
            {"symbol": "AAPL", "qty": "10", "side": "long"}
        ]

        orders = [
            {
                "symbol": "AAPL",
                "qty": "10",
                "side": "sell",
                "type": "stop",
                "stop_price": "0",
            }
        ]

        result = verify_protective_stops(positions, orders)

        self.assertFalse(result["approved"])


if __name__ == "__main__":
    unittest.main()
