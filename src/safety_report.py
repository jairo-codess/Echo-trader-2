
# src/safety_report.py
# Commit: Add ECHO safety dashboard reporting


def build_safety_report(approval):
    if not isinstance(approval, dict):
        return {
            "status": "BLOCKED",
            "approved": False,
            "summary": "Safety approval data is unavailable.",
            "checks": [],
            "rejection_reasons": [
                "Invalid or missing approval report."
            ],
        }

    checks = approval.get("checks", [])
    checks = checks if isinstance(checks, list) else []

    safe_checks = []

    for check in checks:
        if not isinstance(check, dict):
            continue

        safe_checks.append({
            "name": str(check.get("name", "Unknown check")),
            "passed": check.get("passed") is True,
            "reason": str(check.get("reason", "No details available.")),
        })

    approved = (
        approval.get("approved") is True
        and bool(safe_checks)
        and all(check["passed"] for check in safe_checks)
    )

    failed = [
        check["name"]
        for check in safe_checks
        if not check["passed"]
    ]

    return {
        "status": "APPROVED" if approved else "BLOCKED",
        "approved": approved,
        "checks_passed": sum(
            1 for check in safe_checks if check["passed"]
        ),
        "checks_total": len(safe_checks),
        "summary": (
            "All safety checks passed."
            if approved
            else "One or more safety checks failed."
        ),
        "failed_checks": failed,
        "checks": safe_checks,
        "rejection_reasons": (
            approval.get("rejection_reasons", [])
            if isinstance(approval.get("rejection_reasons", []), list)
            else []
        ),
        "order_execution": False,
    }
