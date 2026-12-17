
from datetime import datetime, timezone

from src.central_safety_gate import evaluate_safety_gate


APPROVAL_MAX_AGE_SECONDS = 60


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
    Combines ECHO safety checks into one final approval.

    This function only evaluates safety.
    It never submits, modifies, or cancels orders.
    """

    approval_time = datetime.now(timezone.utc)

    gate = evaluate_safety_gate(
        paper_mode=paper_mode,
        market_status=market_status,
        signal_validation=signal_validation,
        volatility_filter=volatility_filter,
        market_confirmation=market_confirmation,
        portfolio_risk=portfolio_risk,
        account_risk=account_risk,
    )

    if not isinstance(gate, dict):
        return {
            "approved": False,
            "status": "BLOCKED",
            "rejection_reasons": [
                "Safety gate returned an invalid response."
            ],
            "approval_timestamp_utc": approval_time.isoformat(),
            "approval_max_age_seconds": APPROVAL_MAX_AGE_SECONDS,
            "order_execution": False,
        }

    protective_ok = (
        isinstance(protective_stop_report, dict)
        and protective_stop_report.get("approved") is True
    )

    gate_approved = gate.get("approved") is True
    all_approved = gate_approved and protective_ok

    reasons = list(gate.get("rejection_reasons", []))

    if not protective_ok:
        reasons.append(
            "Protective stop verification failed or is unavailable."
        )

    checks = list(gate.get("checks", []))

    checks.append({
        "name": "Protective stop verification",
        "passed": protective_ok,
        "reason": (
            "Protective stop verification passed."
            if protective_ok
            else "Protective stop verification failed or is unavailable."
        ),
    })

    return {
        "approved": all_approved,
        "status": "APPROVED" if all_approved else "BLOCKED",
        "checks_passed": (
            gate.get("checks_passed", 0) + int(protective_ok)
        ),
        "checks_total": gate.get("checks_total", 0) + 1,
        "rejection_reasons": reasons,
        "checks": checks,
        "timestamp": gate.get("timestamp"),
        "approval_timestamp_utc": approval_time.isoformat(),
        "approval_max_age_seconds": APPROVAL_MAX_AGE_SECONDS,
        "order_execution": False,
    }
