
from src.config import MODE, PAPER_MODE, credentials_configured
from src.alpaca_client import get_account_overview
from src.database import initialize_database, get_risk_state


def run_system_check():
    results = {}

    results["Trading Mode"] = (
        "PAPER MODE" if PAPER_MODE and MODE == "paper" else "BLOCKED"
    )

    results["Alpaca Credentials"] = (
        "Configured" if credentials_configured() else "Missing"
    )

    try:
        initialize_database()
        results["Database"] = "Ready"
    except Exception as error:
        results["Database"] = f"Error: {error}"

    try:
        account = get_account_overview()

        results["Alpaca Connection"] = "Connected"
        results["Account Status"] = account["status"]
        results["Open Positions"] = str(len(account["positions"]))

        state = get_risk_state()
        results["Risk Baseline"] = (
            "Initialized" if state else "Not initialized"
        )

    except Exception as error:
        results["Alpaca Connection"] = f"Unavailable: {error}"

    results["Order Execution"] = "DISABLED"
    results["Live Trading"] = "LOCKED"

    return results
