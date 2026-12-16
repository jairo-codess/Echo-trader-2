
# src/safety_history.py
# Commit: Add ECHO safety history reader

import json

from src.database import get_recent_risk_events


def get_safety_history(limit=30):
    rows = get_recent_risk_events(limit=limit)

    history = []

    for row in rows:
        message = row.get("message", "{}")

        try:
            event = json.loads(message)
        except (TypeError, ValueError):
            event = {}

        history.append({
            "id": row.get("id"),
            "timestamp": row.get("timestamp"),
            "level": row.get("level", "UNKNOWN"),
            "symbol": event.get("symbol"),
            "decision": event.get("decision"),
            "status": event.get("status", "UNKNOWN"),
            "checks_passed": event.get("checks_passed", 0),
            "checks_total": event.get("checks_total", 0),
            "failed_checks": event.get("failed_checks", []),
            "message": message,
        })

    return history


def get_safety_history_summary(limit=100):
    history = get_safety_history(limit)

    approved = sum(
        1 for event in history
        if event["status"] == "APPROVED"
    )

    blocked = sum(
        1 for event in history
        if event["status"] == "BLOCKED"
    )

    return {
        "total_events": len(history),
        "approved": approved,
        "blocked": blocked,
        "history": history,
    }
