
# src/central_safety_gate.py
# Commit: Add centralized safety gate

from datetime import datetime, timezone


def _is_dict(value):
    return isinstance(value, dict)


def _approved(value):
    return (
        _is_dict(value)
        and value.get("approved") is True
    )


def evaluate_safety_gate(
    paper_mode,
    market_status,
    signal_validation,
    volatility_filter,
    market_confirmation,
    portfolio_risk,
    account_risk,
):
    """
    Final safety checkpoint for ECHO.

    This function does not submit orders.
    Missing or invalid safety information causes rejection.
    """

    checks = []

    def add_check(name, passed, reason):
        checks.append({
            "name": name,
            "passed": bool(passed),
            "reason": reason,
        })

    # 1. Paper-mode enforcement
    add_check(
        "Paper mode",
        paper_mode is True,
        "Paper mode is enabled."
        if paper_mode is True
        else "Paper mode is not explicitly enabled."
    )

    # 2. Market session
    session = (
        market_status.get("session")
        if _is_dict(market_status)
        else market_status
    )

    add_check(
        "Market session",
        str(session).upper() in ("REG", "REGULAR"),
        "Regular market session confirmed."
        if str(session).upper() in ("REG", "REGULAR")
        else "Market is not confirmed to be in regular session."
    )

    # 3. Signal validation
    add_check(
        "Signal validation",
        _approved(signal_validation),
        "Signal passed validation."
        if _approved(signal_validation)
        else "Signal validation failed or approval is missing."
    )

    # 4. Volatility filter
    add_check(
        "Volatility filter",
        _approved(volatility_filter),
        "Volatility conditions passed."
        if _approved(volatility_filter)
        else "Volatility conditions failed or approval is missing."
    )

    # 5. SPY / QQQ market confirmation
    add_check(
        "Market confirmation",
        _approved(market_confirmation),
        "Market direction confirmed."
        if _approved(market_confirmation)
        else "Market confirmation failed or approval is missing."
    )

    # 6. Portfolio risk
    add_check(
        "Portfolio risk",
        _approved(portfolio_risk),
        "Portfolio risk checks passed."
        if _approved(portfolio_risk)
        else "Portfolio risk failed or approval is missing."
    )

    # 7. Account risk
    add_check(
        "Account risk",
        _approved(account_risk),
        "Account risk checks passed."
        if _approved(account_risk)
        else "Account risk failed or approval is missing."
    )

    rejected = [check for check in checks if not check["passed"]]

    approved = len(rejected) == 0

    return {
        "approved": approved,
        "status": "APPROVED" if approved else "BLOCKED",
        "checks_passed": len(checks) - len(rejected),
        "checks_total": len(checks),
        "rejection_reasons": [
            check["reason"] for check in rejected
        ],
        "checks": checks,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "order_execution": False,
    }
