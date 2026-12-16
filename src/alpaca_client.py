
from alpaca.trading.client import TradingClient
from src.config import (
    ALPACA_API_KEY,
    ALPACA_SECRET_KEY,
    PAPER_MODE,
    credentials_configured
)


def connect_alpaca():
    if not PAPER_MODE:
        raise RuntimeError("Live trading is disabled.")

    if not credentials_configured():
        raise RuntimeError("Alpaca credentials are missing.")

    client = TradingClient(
        ALPACA_API_KEY,
        ALPACA_SECRET_KEY,
        paper=True
    )

    return client


def get_account():
    client = connect_alpaca()
    return client.get_account()
