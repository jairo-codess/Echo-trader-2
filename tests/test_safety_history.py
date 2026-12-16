
# tests/test_safety_history.py

import unittest
from unittest.mock import patch

from src.safety_history import (
    get_safety_history,
    get_safety_history_summary,
)


class TestSafetyHistory(unittest.TestCase):

    @patch("src.safety_history.get_recent_risk_events")
    def test_history_parses_saved_event(self, mock_events):
        mock_events.return_value = [{
            "id": 1,
            "timestamp": "2026-12-16T12:00:00+00:00",
            "level": "WARNING",
            "message": (
                '{"symbol":"AAPL","decision":"LONG",'
                '"status":"BLOCKED","checks_passed":6,'
                '"checks_total":8,"failed_checks":[]}'
            ),
        }]

        history = get_safety_history()

        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["symbol"], "AAPL")
        self.assertEqual(history[0]["status"], "BLOCKED")

    @patch("src.safety_history.get_recent_risk_events")
    def test_invalid_json_does_not_crash(self, mock_events):
        mock_events.return_value = [{
            "id": 2,
            "timestamp": "2026-12-16T12:00:00+00:00",
            "level": "WARNING",
            "message": "invalid json",
        }]

        history = get_safety_history()

        self.assertEqual(history[0]["status"], "UNKNOWN")

    @patch("src.safety_history.get_recent_risk_events")
    def test_summary_counts_events(self, mock_events):
        mock_events.return_value = [
            {"id": 1, "timestamp": "now", "level": "INFO",
             "message": '{"status":"APPROVED"}'},
            {"id": 2, "timestamp": "now", "level": "WARNING",
             "message": '{"status":"BLOCKED"}'},
        ]

        summary = get_safety_history_summary()

        self.assertEqual(summary["total_events"], 2)
        self.assertEqual(summary["approved"], 1)
        self.assertEqual(summary["blocked"], 1)


if __name__ == "__main__":
    unittest.main()
