
# tests/test_central_safety_gate.py

import unittest

from src.central_safety_gate import evaluate_safety_gate


def passing_inputs():
    return {
        "paper_mode": True,
        "market_status": {"session": "REG"},
        "signal_validation": {"approved": True},
        "volatility_filter": {"approved": True},
        "market_confirmation": {"approved": True},
        "portfolio_risk": {"approved": True},
        "account_risk": {"approved": True},
    }


class TestCentralSafetyGate(unittest.TestCase):

    def test_all_checks_pass(self):
        result = evaluate_safety_gate(**passing_inputs())

        self.assertTrue(result["approved"])
        self.assertEqual(result["status"], "APPROVED")
        self.assertEqual(result["checks_passed"], 7)
        self.assertEqual(result["checks_total"], 7)
        self.assertFalse(result["order_execution"])

    def test_paper_mode_disabled(self):
        inputs = passing_inputs()
        inputs["paper_mode"] = False

        result = evaluate_safety_gate(**inputs)

        self.assertFalse(result["approved"])
        self.assertEqual(result["status"], "BLOCKED")

    def test_missing_signal_approval(self):
        inputs = passing_inputs()
        inputs["signal_validation"] = {}

        result = evaluate_safety_gate(**inputs)

        self.assertFalse(result["approved"])

    def test_failed_volatility_filter(self):
        inputs = passing_inputs()
        inputs["volatility_filter"] = {"approved": False}

        result = evaluate_safety_gate(**inputs)

        self.assertFalse(result["approved"])

    def test_market_confirmation_missing(self):
        inputs = passing_inputs()
        inputs["market_confirmation"] = None

        result = evaluate_safety_gate(**inputs)

        self.assertFalse(result["approved"])

    def test_portfolio_risk_rejected(self):
        inputs = passing_inputs()
        inputs["portfolio_risk"] = {"approved": False}

        result = evaluate_safety_gate(**inputs)

        self.assertFalse(result["approved"])

    def test_account_risk_rejected(self):
        inputs = passing_inputs()
        inputs["account_risk"] = {"approved": False}

        result = evaluate_safety_gate(**inputs)

        self.assertFalse(result["approved"])

    def test_non_regular_market_session(self):
        inputs = passing_inputs()
        inputs["market_status"] = {"session": "CLOSED"}

        result = evaluate_safety_gate(**inputs)

        self.assertFalse(result["approved"])

    def test_multiple_failures_are_reported(self):
        inputs = passing_inputs()
        inputs["paper_mode"] = False
        inputs["account_risk"] = {"approved": False}
        inputs["market_status"] = {"session": "CLOSED"}

        result = evaluate_safety_gate(**inputs)

        self.assertFalse(result["approved"])
        self.assertGreaterEqual(len(result["rejection_reasons"]), 3)


if __name__ == "__main__":
    unittest.main()
