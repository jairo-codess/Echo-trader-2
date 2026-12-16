
# src/safety_logger.py
# Commit: Add persistent ECHO safety logging

import json
import math

from src.database import initialize_database, log_risk_event
from src.safety_audit import create_safety_event


def _valid_equity(value):
    try:
        if value is None or isinstance(value, bool):
            return None

        number = float(value)

        if not math.isfinite(number) or number <= 0:
            return None

        return number

    except (TypeError, ValueError):
        return None


def record_safety_event(
    approval,
    symbol=None,
    decision=None,
    equity=None,
):
    event = create_safety_event(
        approval,
        symbol=symbol,
        decision=decision,
    )

    message = json.dumps(
        event,
        separators=(",", ":"),
        sort_keys=True,
    )

    level = "INFO" if event["approved"] else "WARNING"

    initialize_database()

    log_risk_event(
        event_type="SAFETY_APPROVAL",
        message=message,
        equity=_valid_equity(equity),
        level=level,
    )

    return {
        "saved": True,
        "status": event["status"],
        "symbol": event["symbol"],
        "event_type": event["event_type"],
    }
