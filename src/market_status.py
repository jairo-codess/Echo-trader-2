
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo

from alpaca.trading.client import TradingClient
from alpaca.trading.requests import GetCalendarRequest

from src.config import ALPACA_API_KEY, ALPACA_SECRET_KEY


EASTERN = ZoneInfo("America/New_York")


def normalize_date(value):
    return datetime.fromisoformat(str(value)[:10]).date()


def normalize_time(value):
    if isinstance(value, datetime):
        return value.time().replace(tzinfo=None)

    if isinstance(value, time):
        return value.replace(tzinfo=None)

    return datetime.strptime(
        str(value)[:5],
        "%H:%M"
    ).time()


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
                start=now.date() - timedelta(days=10),
                end=now.date()
            )
        )

        today = None
        previous_sessions = []

        for day in calendar:
            day_date = normalize_date(day.date)

            if day_date == now.date():
                today = day

            elif day_date < now.date():
                previous_sessions.append(day)

        if previous_sessions:
            previous_session = previous_sessions[-1]

            previous_date = normalize_date(
                previous_session.date
            )

            previous_close = normalize_time(
                previous_session.close
            )

            result["last_session_date"] = str(previous_date)

            result["last_session_close"] = datetime.combine(
                previous_date,
                previous_close,
                tzinfo=EASTERN
            ).isoformat()

        if clock.is_open:
            result["session"] = "REGULAR"
            result["message"] = (
                "Regular market session is open."
            )

        elif today is None:
            result["session"] = "CLOSED"
            result["message"] = (
                "No regular trading session today. "
                "Weekend or market holiday."
            )

        else:
            market_open_time = normalize_time(today.open)
            market_close_time = normalize_time(today.close)

            market_open = datetime.combine(
                now.date(),
                market_open_time,
                tzinfo=EASTERN
            )

            market_close = datetime.combine(
                now.date(),
                market_close_time,
                tzinfo=EASTERN
            )

            premarket_open = datetime.combine(
                now.date(),
                time(4, 0),
                tzinfo=EASTERN
            )

            after_hours_close = datetime.combine(
                now.date(),
                time(20, 0),
                tzinfo=EASTERN
            )

            if premarket_open <= now < market_open:
                result["session"] = "PRE-MARKET"
                result["message"] = (
                    "Pre-market hours. Regular session "
                    "has not opened."
                )

            elif market_close <= now < after_hours_close:
                result["session"] = "AFTER-HOURS"
                result["message"] = (
                    "After-hours session. Regular market "
                    "is closed."
                )

            else:
                result["session"] = "CLOSED"
                result["message"] = (
                    "The regular market is closed."
                )

        return result

    except Exception as error:
        result["session"] = "UNKNOWN"
        result["message"] = (
            f"Market status error: {error}"
        )
        return result
