
# src/final_approval.py
# Commit: Combine ECHO final safety checks

from src.central_safety_gate import evaluate_safety_gate


def evaluate_final_approval(
    paper_mode,
    market_status,
    signal_validation,
    volatility_filter,
    market_confirmation,
    portfolio_risk,
    account_risk,
    protective_stop_report,
):
    """
    Combines ECHO's safety checks into one final approval.

    This is an approval decision only.
    It never submits, modifies, or cancels orders.
    """

    gate = evaluate_safety_gate(
        paper_mode=paper_mode,
        market_status=market_status,
        signal_validation=signal_validation,
        volatility_filter=volatility_filter,
        market_confirmation=market_confirmation,
        portfolio_risk=portfolio_risk,
        account_risk=account_risk,
    )

    protective_ok = (
        isinstance(protective_stop_report, dict)
        and protective_stop_report.get("approved") is True
    )

    all_approved = gate["approved"] and protective_ok

    reasons = list(gate["rejection_reasons"])

    if not protective_ok:
        reasons.append(
            "Protective stop verification failed or is unavailable."
        )

    return {
        "approved": all_approved,
        "status": "APPROVED" if all_approved else "BLOCKED",
        "checks_passed": (
            gate["checks_passed"] + int(protective_ok)
        ),
        "checks_total": gate["checks_total"] + 1,
        "rejection_reasons": reasons,
        "checks": gate["checks"] + [{
            "name": "Protective stop verification",
            "passed": protective_ok,
            "reason": (
                "Protective stop verification passed."
                if protective_ok
                else "Protective stop verification failed or is unavailable."
            ),
        }],
        "timestamp": gate["timestamp"],
        "order_execution": False,
    }
