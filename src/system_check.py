
from src.config import (
    APP_NAME,
    MODE,
    credentials_configured,
    DATABASE_PATH,
)
from src.alpaca_client import get_trading_client
from src.database import initialize_database
from pathlib import Path


def run_system_check():
    results = {}

    # Trading mode safety
    results["Trading Mode"] = (
        "PAPER MODE" if MODE == "paper" else "BLOCKED"
    )

    # Credentials
    results["Alpaca Credentials"] = (
        "Configured" if credentials_configured()
        else "Missing"
    )

    # Database
    try:
        initialize_database()
        results["Database"] = "Ready"
    except Exception as error:
        results["Database"] = f"Error: {error}"

    # Broker connection
    try:
        client = get_trading_client()
        if client:
            client.get_account()
            results["Alpaca Connection"] = "Connected"
        else:
            results["Alpaca Connection"] = "Not configured"
    except Exception as error:
        results["Alpaca Connection"] = f"Unavailable: {error}"

    return results
