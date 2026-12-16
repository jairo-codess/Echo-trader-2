
from alpaca.trading.client import TradingClient

from src.config import (
    ALPACA_API_KEY,
    ALPACA_SECRET_KEY,
    PAPER_MODE,
    credentials_configured,
)


def connect_alpaca():
    if not PAPER_MODE:
        raise RuntimeError("Live trading is disabled.")

    if not credentials_configured():
        raise RuntimeError("Alpaca credentials are missing.")

    return TradingClient(
        ALPACA_API_KEY,
        ALPACA_SECRET_KEY,
        paper=True,
    )


def get_account():
    client = connect_alpaca()
    return client.get_account()


def get_positions():
    client = connect_alpaca()
    return client.get_all_positions()


def get_account_overview():
    account = get_account()

    return {
        "equity": float(account.equity),
        "buying_power": float(account.buying_power),
        "cash": float(account.cash),
        "status": str(account.status),
        "positions": get_positions(),
    }
