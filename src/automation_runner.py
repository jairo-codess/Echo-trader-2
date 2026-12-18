"""Long-running, scan-only ECHO worker.

This process never approves or submits orders. It only scans and ranks
opportunities during the regular US equity session.
"""
import os
import time
from datetime import datetime, timezone

from src.ai_engine import rank_opportunities
from src.database import log_decision, log_event
from src.market_intelligence import scan_watchlist
from src.market_status import get_market_status


def scan_interval_seconds():
    """Return a safe scan interval; one minute is the default."""
    raw = os.getenv("ECHO_SCAN_INTERVAL_SECONDS", "60")
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = 60
    # Prevent accidental API hammering and keep the requested 60s default.
    return max(60, min(value, 3600))


def _is_regular_session(status):
    return (
        isinstance(status, dict)
        and str(status.get("session", "")).upper()
        in ("REG", "REGULAR")
    )


def run_scan_cycle():
    """Run one market check and, only in regular hours, one scan."""
    checked_at = datetime.now(timezone.utc).isoformat()

    try:
        market = get_market_status()
    except Exception as exc:
        market = {"session": "UNKNOWN", "message": str(exc)}

    if not _is_regular_session(market):
        result = {
            "success": True,
            "scanned": False,
            "reason": "Regular market session is not active.",
            "session": (
                market.get("session", "UNKNOWN")
                if isinstance(market, dict) else "UNKNOWN"
            ),
            "checked_at": checked_at,
            "paper_only": True,
            "orders_submitted": False,
        }
        try:
            log_event(
                "Scheduled scan skipped: regular market session inactive.",
                level="INFO",
            )
        except Exception:
            pass
        return result

    try:
        raw_results = scan_watchlist(market)
        intelligence = rank_opportunities(raw_results, market)
        all_results = intelligence.get("all_results", raw_results)

        for item in all_results:
            if not isinstance(item, dict):
                continue
            try:
                log_decision(
                    symbol=item.get("symbol", "UNKNOWN"),
                    decision=item.get("decision", "UNAVAILABLE"),
                    confidence=item.get("confidence", 0),
                    explanation=item.get("message", ""),
                )
            except Exception:
                # A logging failure must not turn into an order attempt.
                pass

        result = {
            "success": True,
            "scanned": True,
            "session": market.get("session", "UNKNOWN"),
            "qualified_count": int(
                intelligence.get("qualified_count", 0) or 0
            ),
            "ranking_status": intelligence.get(
                "status", "UNKNOWN"
            ),
            "checked_at": checked_at,
            "paper_only": True,
            "orders_submitted": False,
        }
        try:
            log_event(
                "Scheduled market scan completed: "
                f"{result['qualified_count']} qualified opportunities.",
                level="INFO",
            )
        except Exception:
            pass
        return result

    except Exception as exc:
        try:
            log_event(
                f"Scheduled market scan failed: {exc}",
                level="ERROR",
            )
        except Exception:
            pass
        return {
            "success": False,
            "scanned": False,
            "reason": str(exc),
            "checked_at": checked_at,
            "paper_only": True,
            "orders_submitted": False,
        }


def run_forever():
    """Run the scan cycle on a persistent host, defaulting to every 60s."""
    if os.getenv("ECHO_AUTO_SCAN_ENABLED", "false").strip().lower() not in (
        "1", "true", "yes", "on"
    ):
        raise RuntimeError(
            "Automatic scanning is disabled. Set ECHO_AUTO_SCAN_ENABLED=true "
            "on the worker host to enable scan-only automation."
        )

    interval = scan_interval_seconds()
    log_event(
        f"ECHO scan-only worker started; interval={interval}s.",
        level="INFO",
    )

    while True:
        started = time.monotonic()
        run_scan_cycle()
        elapsed = time.monotonic() - started
        time.sleep(max(1, interval - elapsed))


if __name__ == "__main__":
    run_forever()
