
import importlib

from src.config import (
    PAPER_MODE,
    ALPACA_API_KEY,
    ALPACA_SECRET_KEY,
)


REQUIRED_COMPONENTS = {
    "paper_executor": [
        "get_paper_client",
        "submit_paper_order",
    ],
    "paper_controller": [
        "prepare_paper_trade",
        "execute_prepared_paper_trade",
    ],
    "paper_sizing": [
        "calculate_paper_quantity",
    ],
    "paper_trade_limits": [
        "evaluate_paper_trade_limits",
    ],
    "paper_preflight": [
        "run_paper_preflight",
    ],
    "paper_monitor": [
        "get_paper_monitoring_report",
    ],
    "paper_trade_ledger": [
        "record_paper_order",
        "get_paper_ledger_history",
        "get_paper_trades_today",
    ],
    "paper_reconciliation": [
        "reconcile_paper_orders",
    ],
    "paper_dashboard": [
        "render_paper_dashboard",
    ],
}


def run_paper_system_check():
    checks = []

    def add_check(name, passed, details):
        checks.append({
            "name": name,
            "passed": bool(passed),
            "details": str(details),
        })

    add_check(
        "Paper mode enabled",
        PAPER_MODE is True,
        "Paper mode is enabled."
        if PAPER_MODE is True
        else "PAPER_MODE must be explicitly True.",
    )

    credentials_ready = bool(
        ALPACA_API_KEY and ALPACA_SECRET_KEY
    )

    add_check(
        "Alpaca credentials configured",
        credentials_ready,
        "Credentials are present."
        if credentials_ready
        else "One or more credentials are missing.",
    )

    for module_name, functions in REQUIRED_COMPONENTS.items():
        try:
            module = importlib.import_module(
                f"src.{module_name}"
            )

            missing = [
                function_name
                for function_name in functions
                if not callable(
                    getattr(module, function_name, None)
                )
            ]

            if missing:
                add_check(
                    module_name,
                    False,
                    "Missing functions: " + ", ".join(missing),
                )
            else:
                add_check(
                    module_name,
                    True,
                    "Module and required functions loaded.",
                )

        except Exception as exc:
            add_check(
                module_name,
                False,
                f"Import failed: {exc}",
            )

    passed = sum(
        1 for check in checks if check["passed"]
    )

    failed = len(checks) - passed

    return {
        "success": failed == 0,
        "paper_only": True,
        "automatic_execution_enabled": False,
        "checks_passed": passed,
        "checks_failed": failed,
        "total_checks": len(checks),
        "checks": checks,
    }
