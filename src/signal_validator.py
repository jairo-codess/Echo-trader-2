
# Commit message: Strengthen signal validation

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
    if isinstance(value, bool):
        return False

    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def _valid_vote_count(value):
    if not _finite_number(value):
        return False

    number = float(value)
    return number.is_integer() and 0 <= number <= 3


def validate_signal(
    result,
    market_status=None,
    max_age_seconds=120,
):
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

    if not _finite_number(max_age_seconds):
        return reject("Invalid maximum candle age.")

    if float(max_age_seconds) <= 0:
        return reject("Maximum candle age must be positive.")

    missing = [
        field for field in REQUIRED_FIELDS
        if field not in result
    ]

    if missing:
        return reject(
            "Missing required fields: " + ", ".join(missing)
        )

    symbol = str(result.get("symbol", "")).strip().upper()

    if not symbol:
        return reject("Symbol is missing.")

    decision = str(result.get("decision", "")).strip().upper()

    if decision not in ("LONG", "SHORT", "NO TRADE"):
        return reject("Unrecognized scanner decision.")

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

    price = float(result["price"])
    ema_9 = float(result["ema_9"])
    ema_21 = float(result["ema_21"])
    rsi = float(result["rsi"])
    volume_ratio = float(result["volume_ratio"])

    if price <= 0:
        return reject("Price must be positive.")

    if ema_9 <= 0 or ema_21 <= 0:
        return reject("EMA values must be positive.")

    if not 0 <= rsi <= 100:
        return reject("RSI is outside its valid range.")

    if volume_ratio <= 0:
        return reject("Volume ratio must be positive.")

    if result.get("volume_confirmed") is not True:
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

    if age > float(max_age_seconds):
        return reject("Market candle is too old.")

    if decision == "LONG":
        if not _valid_vote_count(result.get("bullish_votes")):
            return reject("Invalid bullish vote count.")

        if float(result["bullish_votes"]) != 3:
            return reject("LONG requires three bullish votes.")

        if ema_9 <= ema_21:
            return reject("LONG requires EMA 9 above EMA 21.")

    elif decision == "SHORT":
        if not _valid_vote_count(result.get("bearish_votes")):
            return reject("Invalid bearish vote count.")

        if float(result["bearish_votes"]) != 3:
            return reject("SHORT requires three bearish votes.")

        if ema_9 >= ema_21:
            return reject("SHORT requires EMA 9 below EMA 21.")

    return {
        "valid": True,
        "reason": (
            "Signal passed validation."
            if decision != "NO TRADE"
            else "Scanner result is valid but has no trade direction."
        ),
        "symbol": symbol,
        "decision": decision,
        "candle_age_seconds": round(age, 2),
    }
