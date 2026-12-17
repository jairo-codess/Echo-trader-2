
from datetime import datetime, timezone


MAX_SIGNAL_AGE_SECONDS = 120
FUTURE_TIMESTAMP_TOLERANCE_SECONDS = 5


def validate_signal_freshness(opportunity):
    """
    Rejects missing, malformed, stale, or future-dated signals.

    Uses the scanner's actual timestamp fields.
    Preparation guard only; never submits orders.
    """

    if not isinstance(opportunity, dict):
        return {
            "approved": False,
            "status": "BLOCKED",
            "reason": "Invalid opportunity data.",
        }

    signal = opportunity.get("result", opportunity)

    if not isinstance(signal, dict):
        return {
            "approved": False,
            "status": "BLOCKED",
            "reason": "Invalid scanner signal.",
        }

    timestamp_value = (
        signal.get("latest_timestamp")
        or signal.get("timestamp")
    )

    if not isinstance(timestamp_value, str):
        return {
            "approved": False,
            "status": "BLOCKED",
            "reason": "Signal timestamp is missing.",
        }

    try:
        timestamp = datetime.fromisoformat(
            timestamp_value.replace("Z", "+00:00")
        )

        if timestamp.tzinfo is None:
            return {
                "approved": False,
                "status": "BLOCKED",
                "reason": "Signal timestamp has no timezone.",
            }

        timestamp = timestamp.astimezone(timezone.utc)
        now = datetime.now(timezone.utc)

        age_seconds = (now - timestamp).total_seconds()

        if age_seconds < -FUTURE_TIMESTAMP_TOLERANCE_SECONDS:
            return {
                "approved": False,
                "status": "BLOCKED",
                "reason": "Signal timestamp is in the future.",
                "age_seconds": age_seconds,
            }

        if age_seconds > MAX_SIGNAL_AGE_SECONDS:
            return {
                "approved": False,
                "status": "STALE",
                "reason": "Signal is older than the allowed age.",
                "age_seconds": age_seconds,
            }

        return {
            "approved": True,
            "status": "FRESH",
            "age_seconds": max(0, age_seconds),
            "timestamp_utc": timestamp.isoformat(),
            "max_age_seconds": MAX_SIGNAL_AGE_SECONDS,
            "paper_only": True,
        }

    except (TypeError, ValueError, OverflowError):
        return {
            "approved": False,
            "status": "BLOCKED",
            "reason": "Signal timestamp is invalid.",
        }
