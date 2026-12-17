
from src.market_status import get_market_status


def _rejected(reason, session="UNKNOWN"):
    return {
        "approved": False,
        "reason": reason,
        "session": session,
        "paper_only": True,
        "live_execution": False,
    }


def validate_current_paper_market():
    try:
        status = get_market_status()

        if not isinstance(status, dict):
            return _rejected(
                "Invalid market status response."
            )

        session = str(
            status.get("session", "")
        ).upper()

        if session not in ("REG", "REGULAR"):
            return _rejected(
                "Regular market session is not active.",
                session or "UNKNOWN",
            )

        return {
            "approved": True,
            "session": session,
            "paper_only": True,
            "live_execution": False,
        }

    except Exception as exc:
        return _rejected(
            f"Market validation failed: {exc}"
        )
