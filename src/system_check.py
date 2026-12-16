
from src.config import MODE, credentials_configured
from src.alpaca_client import get_account
from src.database import initialize_database


def run_system_check():
    results = {}

    results["Trading Mode"] = (
        "PAPER MODE" if MODE == "paper" else "BLOCKED"
    )

    results["Alpaca Credentials"] = (
        "Configured" if credentials_configured()
        else "Missing"
    )

    try:
        initialize_database()
        results["Database"] = "Ready"
    except Exception:
        results["Database"] = "Error"

    try:
        account = get_account()
        results["Alpaca Connection"] = (
            "Connected" if account else "Unavailable"
        )
    except Exception:
        results["Alpaca Connection"] = "Unavailable"

    return results
