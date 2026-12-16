
# tests/test_final_approval.py

import unittest

from src.final_approval import evaluate_final_approval


class TestFinalApproval(unittest.TestCase):

    def setUp(self):
        self.inputs = {
            "paper_mode": True,
            "market_status": {"session": "REG"},
            "signal_validation": {"approved": True},
            "volatility_filter": {"approved": True},
            "market_confirmation": {"approved": True},
            "portfolio_risk": {"approved": True},
            "account_risk": {"approved": True},
            "protective_stop_report": {"approved": True},
        }

    def test_every_check_passes(self):
        result = evaluate_final_approval(**self.inputs)

        self.assertTrue(result["approved"])
        self.assertEqual(result["status"], "APPROVED")
        self.assertEqual(result["checks_passed"], 8)
        self.assertEqual(result["checks_total"], 8)
        self.assertFalse(result["order_execution"])

    def test_protective_stops_missing(self):
        self.inputs["protective_stop_report"] = None

        result = evaluate_final_approval(**self.inputs)

        self.assertFalse(result["approved"])
        self.assertEqual(result["status"], "BLOCKED")

    def test_protective_stops_rejected(self):
        self.inputs["protective_stop_report"] = {
            "approved": False
        }

        result = evaluate_final_approval(**self.inputs)

        self.assertFalse(result["approved"])

    def test_safety_gate_failure_blocks_final_approval(self):
        self.inputs["account_risk"] = {"approved": False}

        result = evaluate_final_approval(**self.inputs)

        self.assertFalse(result["approved"])

    def test_paper_mode_failure_blocks_final_approval(self):
        self.inputs["paper_mode"] = False

        result = evaluate_final_approval(**self.inputs)

        self.assertFalse(result["approved"])

    def test_missing_protective_approval_is_rejected(self):
        self.inputs["protective_stop_report"] = {}

        result = evaluate_final_approval(**self.inputs)

        self.assertFalse(result["approved"])
        self.assertEqual(result["checks_passed"], 7)


if __name__ == "__main__":
    unittest.main()
