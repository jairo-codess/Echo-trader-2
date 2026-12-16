
# tests/test_safety_report.py

import unittest

from src.safety_report import build_safety_report


class TestSafetyReport(unittest.TestCase):

    def test_all_checks_pass(self):
        approval = {
            "approved": True,
            "checks": [
                {"name": "Paper mode", "passed": True},
                {"name": "Account risk", "passed": True},
            ],
            "rejection_reasons": [],
        }

        result = build_safety_report(approval)

        self.assertTrue(result["approved"])
        self.assertEqual(result["status"], "APPROVED")
        self.assertEqual(result["checks_passed"], 2)

    def test_failed_check_blocks_report(self):
        approval = {
            "approved": True,
            "checks": [
                {"name": "Paper mode", "passed": True},
                {"name": "Portfolio risk", "passed": False},
            ],
        }

        result = build_safety_report(approval)

        self.assertFalse(result["approved"])
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIn("Portfolio risk", result["failed_checks"])

    def test_missing_approval_blocks_report(self):
        result = build_safety_report(None)

        self.assertFalse(result["approved"])
        self.assertEqual(result["status"], "BLOCKED")

    def test_empty_checks_block_report(self):
        result = build_safety_report({
            "approved": True,
            "checks": [],
        })

        self.assertFalse(result["approved"])

    def test_execution_remains_disabled(self):
        result = build_safety_report({
            "approved": True,
            "checks": [
                {"name": "Paper mode", "passed": True},
            ],
        })

        self.assertFalse(result["order_execution"])


if __name__ == "__main__":
    unittest.main()
