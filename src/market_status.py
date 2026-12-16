
from datetime import datetime, time
from zoneinfo import ZoneInfo

from alpaca.trading.client import TradingClient

from src.config import ALPACA_API_KEY, ALPACA_SECRET_KEY


EASTERN = ZoneInfo("America/New_York")


def get_market_status():
    now = datetime.now(EASTERN)

    if not ALPACA_API_KEY or not ALPACA_SECRET_KEY:
        return {
            "session": "UNKNOWN",
            "is_open": False,
            "message": "Alpaca credentials unavailable.",
            "timestamp": now.strftime("%Y-%m-%d %I:%M %p ET"),
        }

    try:
        client = TradingClient(
            ALPACA_API_KEY,
            ALPACA_SECRET_KEY,
            paper=True
        )

        clock = client.get_clock()

        if clock.is_open:
            session = "REGULAR"
            message = "The regular stock market session is open."

        else:
            current_time = now.time()

            if now.weekday() < 5 and time(4, 0) <= current_time < time(9, 30):
                session = "PRE-MARKET"
                message = "Pre-market hours. Regular trading is not open."

            elif now.weekday() < 5 and time(16, 0) <= current_time < time(20, 0):
                session = "AFTER-HOURS"
                message = "After-hours session. Regular trading is closed."

            else:
                session = "CLOSED"
                message = "The regular stock market is closed."

        return {
            "session": session,
            "is_open": bool(clock.is_open),
            "message": message,
            "timestamp": now.strftime("%Y-%m-%d %I:%M %p ET"),
            "next_open": str(clock.next_open),
            "next_close": str(clock.next_close),
        }

    except Exception as error:
        return {
            "session": "UNKNOWN",
            "is_open": False,
            "message": f"Market clock unavailable: {error}",
            "timestamp": now.strftime("%Y-%m-%d %I:%M %p ET"),
        }
