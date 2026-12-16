from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from alpaca.trading.client import TradingClient
from alpaca.trading.requests import GetCalendarRequest

from src.config import ALPACA_API_KEY, ALPACA_SECRET_KEY


EASTERN = ZoneInfo("America/New_York")


def get_market_status():
    now = datetime.now(EASTERN)

    result = {
        "session": "UNKNOWN",
        "is_open": False,
        "message": "Market status unavailable.",
        "timestamp": now.strftime("%Y-%m-%d %I:%M %p ET"),
        "next_open": None,
        "next_close": None,
        "last_session_date": None,
        "last_session_close": None,
    }

    if not ALPACA_API_KEY or not ALPACA_SECRET_KEY:
        result["message"] = "Alpaca credentials unavailable."
        return result

    try:
        client = TradingClient(
            ALPACA_API_KEY,
            ALPACA_SECRET_KEY,
            paper=True
        )

        clock = client.get_clock()
        result["is_open"] = bool(clock.is_open)
        result["next_open"] = str(clock.next_open)
        result["next_close"] = str(clock.next_close)

        calendar = client.get_calendar(
            GetCalendarRequest(
                start=(now.date() - timedelta(days=10)),
                end=now.date()
            )
        )

        today = next(
            (day for day in calendar if day.date == now.date()),
            None
        )

        previous_sessions = [
            day for day in calendar
            if day.date < now.date()
        ]

        previous_session = (
            previous_sessions[-1] if previous_sessions else None
        )

        if previous_session:
            result["last_session_date"] = str(previous_session.date)
            result["last_session_close"] = previous_session.close.isoformat()

        if clock.is_open:
            result["session"] = "REGULAR"
            result["message"] = "Regular market session is open."

        elif today:
            market_open = today.open.astimezone(EASTERN)
            market_close = today.close.astimezone(EASTERN)

            premarket_open = market_open.replace(
                hour=4, minute=0, second=0, microsecond=0
            )

            after_hours_close = market_close.replace(
                hour=20, minute=0, second=0, microsecond=0
            )

            if premarket_open <= now < market_open:
                result["session"] = "PRE-MARKET"
                result["message"] = (
                    "Pre-market hours. Regular session has not opened."
                )

            elif market_close <= now < after_hours_close:
                result["session"] = "AFTER-HOURS"
                result["message"] = (
                    "After-hours session. Regular market is closed."
                )

            else:
                result["session"] = "CLOSED"
                result["message"] = "The regular market is closed."

        else:
            result["session"] = "CLOSED"
            result["message"] = (
                "No regular trading session today. "
                "This may be a weekend or market holiday."
            )

        return result

    except Exception as error:
        result["message"] = f"Market status error: {error}"
        return result
