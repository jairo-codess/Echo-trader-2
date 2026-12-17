
from src.market_status import get_market_status


def validate_current_paper_market():
    try:
        status = get_market_status()

        if not isinstance(status, dict):
            return {
                "approved": False,
                "reason": "Invalid market status response.",
            }

        session = str(status.get("session", "")).upper()

        if session not in ("REG", "REGULAR"):
            return {
                "approved": False,
                "reason": "Regular market session is not active.",
                "session": session or "UNKNOWN",
            }

        return {
            "approved": True,
            "session": session,
            "paper_only": True,
            "live_execution": False,
        }

    except Exception as exc:
        return {
            "approved": False,
            "reason": f"Market validation failed: {exc}",
        }
