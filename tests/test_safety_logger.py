
# tests/test_safety_logger.py

import unittest
from unittest.mock import patch

from src.safety_logger import record_safety_event


class TestSafetyLogger(unittest.TestCase):

    @patch("src.safety_logger.log_risk_event")
    @patch("src.safety_logger.initialize_database")
    def test_approved_event_is_saved(
        self,
        mock_initialize,
        mock_log,
    ):
        approval = {
            "approved": True,
            "checks_passed": 1,
            "checks_total": 1,
            "checks": [
                {"name": "Paper mode", "passed": True}
            ],
        }

        result = record_safety_event(
            approval,
            symbol="AAPL",
            decision="LONG",
            equity=1000,
        )

        self.assertTrue(result["saved"])
        self.assertEqual(result["status"], "APPROVED")
        mock_initialize.assert_called_once()
        mock_log.assert_called_once()

    @patch("src.safety_logger.log_risk_event")
    @patch("src.safety_logger.initialize_database")
    def test_blocked_event_is_saved(
        self,
        mock_initialize,
        mock_log,
    ):
        result = record_safety_event({
            "approved": False,
            "checks": [],
        })

        self.assertEqual(result["status"], "BLOCKED")
        mock_log.assert_called_once()

    @patch("src.safety_logger.log_risk_event")
    @patch("src.safety_logger.initialize_database")
    def test_invalid_equity_becomes_none(
        self,
        mock_initialize,
        mock_log,
    ):
        record_safety_event(
            {"approved": False},
            equity=float("nan"),
        )

        saved_equity = mock_log.call_args.kwargs["equity"]

        self.assertIsNone(saved_equity)

    @patch("src.safety_logger.log_risk_event")
    @patch("src.safety_logger.initialize_database")
    def test_symbol_is_preserved(
        self,
        mock_initialize,
        mock_log,
    ):
        result = record_safety_event(
            {"approved": False},
            symbol="msft",
        )

        self.assertEqual(result["symbol"], "MSFT")


if __name__ == "__main__":
    unittest.main()
