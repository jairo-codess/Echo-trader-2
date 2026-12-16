
# tests/test_safety_audit.py

import unittest

from src.safety_audit import create_safety_event


class TestSafetyAudit(unittest.TestCase):

    def test_approved_event(self):
        approval = {
            "approved": True,
            "checks_passed": 2,
            "checks_total": 2,
            "checks": [
                {"name": "Paper mode", "passed": True},
                {"name": "Account risk", "passed": True},
            ],
        }

        event = create_safety_event(
            approval,
            symbol="AAPL",
            decision="LONG",
        )

        self.assertTrue(event["approved"])
        self.assertEqual(event["status"], "APPROVED")
        self.assertEqual(event["symbol"], "AAPL")

    def test_blocked_event_records_failure(self):
        approval = {
            "approved": False,
            "checks": [
                {
                    "name": "Portfolio risk",
                    "passed": False,
                    "reason": "Exposure limit exceeded.",
                }
            ],
        }

        event = create_safety_event(approval)

        self.assertFalse(event["approved"])
        self.assertEqual(event["status"], "BLOCKED")
        self.assertEqual(len(event["failed_checks"]), 1)

    def test_invalid_approval_is_blocked(self):
        event = create_safety_event(None)

        self.assertFalse(event["approved"])
        self.assertEqual(event["status"], "BLOCKED")

    def test_execution_is_never_enabled(self):
        event = create_safety_event({"approved": True})

        self.assertFalse(event["order_execution"])

    def test_symbol_is_normalized(self):
        event = create_safety_event(
            {"approved": False},
            symbol="aapl",
        )

        self.assertEqual(event["symbol"], "AAPL")


if __name__ == "__main__":
    unittest.main()
