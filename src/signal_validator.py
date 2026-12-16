
from datetime import datetime, timezone
import math


REQUIRED_FIELDS = (
    "symbol",
    "decision",
    "price",
    "ema_9",
    "ema_21",
    "rsi",
    "macd",
    "macd_signal",
    "volume_ratio",
)


def _finite_number(value):
    try:
        number = float(value)
        return math.isfinite(number)
    except (TypeError, ValueError, OverflowError):
        return False


def _valid_vote_count(value):
    if isinstance(value, bool):
        return False

    if not _finite_number(value):
        return False

    number = float(value)
    return number.is_integer() and 0 <= number <= 3


def validate_signal(result, market_status=None, max_age_seconds=120):
    if not isinstance(result, dict):
        result = {}

    if not isinstance(market_status, dict):
        market_status = {}

    def reject(reason):
        return {
            "valid": False,
            "reason": reason,
            "symbol": result.get("symbol", "UNKNOWN"),
        }

    missing = [
        field for field in REQUIRED_FIELDS
        if field not in result
    ]

    if missing:
        return reject(
            "Missing required fields: " + ", ".join(missing)
        )

    if market_status.get("session") != "REGULAR":
        return reject("Regular market session is not active.")

    if result.get("feed_used") != "IEX":
        return reject("Signal does not use the IEX feed.")

    if result.get("data_status") != "LIVE":
        return reject("Market data is not classified as live.")

    for field in REQUIRED_FIELDS:
        if field in ("symbol", "decision"):
            continue

        if not _finite_number(result.get(field)):
            return reject(f"Invalid numerical field: {field}")

    if not str(result.get("symbol", "")).strip():
        return reject("Symbol is missing.")

    price = float(result["price"])
    rsi = float(result["rsi"])
    volume_ratio = float(result["volume_ratio"])

    if price <= 0:
        return reject("Price must be positive.")

    if not 0 <= rsi <= 100:
        return reject("RSI is outside its valid range.")

    if volume_ratio <= 0:
        return reject("Volume ratio must be positive.")

    if not result.get("volume_confirmed", False):
        return reject("Volume confirmation failed.")

    timestamp = result.get("latest_timestamp")

    try:
        parsed = datetime.fromisoformat(
            str(timestamp).replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        age = (
            datetime.now(timezone.utc)
            - parsed.astimezone(timezone.utc)
        ).total_seconds()

    except (TypeError, ValueError, OverflowError):
        return reject("Latest candle timestamp is invalid.")

    if age < -5:
        return reject("Candle timestamp is in the future.")

    if age > max_age_seconds:
        return reject("Market candle is too old.")

    decision = str(result["decision"]).upper()

    if decision not in ("LONG", "SHORT", "NO TRADE"):
        return reject("Unrecognized scanner decision.")

    if decision == "LONG":
        votes = result.get("bullish_votes", 0)

        if not _valid_vote_count(votes) or int(votes) != 3:
            return reject("LONG requires three bullish votes.")

    if decision == "SHORT":
        votes = result.get("bearish_votes", 0)

        if not _valid_vote_count(votes) or int(votes) != 3:
            return reject("SHORT requires three bearish votes.")

    return {
        "valid": True,
        "reason": "Signal passed validation.",
        "symbol": result["symbol"],
        "decision": decision,
        "candle_age_seconds": round(age, 2),
    }
