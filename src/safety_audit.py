
# src/safety_audit.py
# Commit: Add structured safety audit events

from datetime import datetime, timezone


def create_safety_event(approval, symbol=None, decision=None):
    if not isinstance(approval, dict):
        approval = {}

    checks = approval.get("checks", [])
    if not isinstance(checks, list):
        checks = []

    failed_checks = []

    for check in checks:
        if not isinstance(check, dict):
            continue

        if check.get("passed") is not True:
            failed_checks.append({
                "name": str(check.get("name", "Unknown")),
                "reason": str(
                    check.get("reason", "No reason provided.")
                ),
            })

    approved = approval.get("approved") is True

    return {
        "event_type": "SAFETY_APPROVAL",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "symbol": str(symbol).upper() if symbol else None,
        "decision": str(decision).upper() if decision else None,
        "status": "APPROVED" if approved else "BLOCKED",
        "approved": approved,
        "checks_passed": approval.get("checks_passed", 0),
        "checks_total": approval.get("checks_total", len(checks)),
        "failed_checks": failed_checks,
        "rejection_reasons": (
            approval.get("rejection_reasons", [])
            if isinstance(approval.get("rejection_reasons", []), list)
            else []
        ),
        "order_execution": False,
    }
