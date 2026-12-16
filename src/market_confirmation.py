
# Commit message: Strengthen SPY and QQQ market confirmation

import math

from src.market_intelligence import get_stock_data


MARKET_SYMBOLS = ("SPY", "QQQ")


def _finite_number(value):
    if isinstance(value, bool):
        return False

    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def analyze_market_symbol(symbol, market_status):
    symbol = str(symbol).strip().upper()

    if symbol not in MARKET_SYMBOLS:
        return {
            "symbol": symbol,
            "eligible": False,
            "direction": "UNCONFIRMED",
            "reason": "Symbol is not an approved market confirmation instrument.",
        }

    if not isinstance(market_status, dict):
        return {
            "symbol": symbol,
            "eligible": False,
            "direction": "UNCONFIRMED",
            "reason": "Market status is invalid.",
        }

    if market_status.get("session") != "REGULAR":
        return {
            "symbol": symbol,
            "eligible": False,
            "direction": "UNCONFIRMED",
            "reason": "Regular market session is not active.",
        }

    try:
        df = get_stock_data(symbol, market_status)

        if df is None or len(df) < 30:
            return {
                "symbol": symbol,
                "eligible": False,
                "direction": "UNCONFIRMED",
                "reason": "Insufficient market data.",
            }

        diagnostics = df.attrs or {}

        if diagnostics.get("feed_used") != "IEX":
            return {
                "symbol": symbol,
                "eligible": False,
                "direction": "UNCONFIRMED",
                "reason": "Market confirmation requires IEX data.",
            }

        if diagnostics.get("data_status") != "LIVE":
            return {
                "symbol": symbol,
                "eligible": False,
                "direction": "UNCONFIRMED",
                "reason": "Market confirmation data is not live.",
            }

        latest = df.iloc[-1]

        ema_9 = latest.get("ema_9")
        ema_21 = latest.get("ema_21")
        close = latest.get("close")

        if not all(
            _finite_number(value)
            for value in (ema_9, ema_21, close)
        ):
            return {
                "symbol": symbol,
                "eligible": False,
                "direction": "UNCONFIRMED",
                "reason": "Invalid market indicators.",
            }

        ema_9 = float(ema_9)
        ema_21 = float(ema_21)
        close = float(close)

        if close <= 0 or ema_9 <= 0 or ema_21 <= 0:
            return {
                "symbol": symbol,
                "eligible": False,
                "direction": "UNCONFIRMED",
                "reason": "Invalid market prices.",
            }

        if ema_9 > ema_21:
            direction = "BULLISH"
        elif ema_9 < ema_21:
            direction = "BEARISH"
        else:
            direction = "NEUTRAL"

        return {
            "symbol": symbol,
            "eligible": True,
            "direction": direction,
            "ema_9": ema_9,
            "ema_21": ema_21,
            "price": close,
            "reason": "Market data passed confirmation checks.",
        }

    except Exception:
        return {
            "symbol": symbol,
            "eligible": False,
            "direction": "UNCONFIRMED",
            "reason": "Market confirmation request failed.",
        }


def analyze_market_confirmation(market_status):
    results = [
        analyze_market_symbol(symbol, market_status)
        for symbol in MARKET_SYMBOLS
    ]

    if not all(result["eligible"] for result in results):
        return {
            "confirmed": False,
            "direction": "UNCONFIRMED",
            "results": results,
            "reason": "One or more market instruments failed validation.",
        }

    directions = [
        result["direction"]
        for result in results
    ]

    if directions == ["BULLISH", "BULLISH"]:
        direction = "BULLISH"
    elif directions == ["BEARISH", "BEARISH"]:
        direction = "BEARISH"
    else:
        direction = "MIXED"

    return {
        "confirmed": direction in ("BULLISH", "BEARISH"),
        "direction": direction,
        "results": results,
        "reason": (
            "SPY and QQQ agree."
            if direction in ("BULLISH", "BEARISH")
            else "SPY and QQQ do not agree."
        ),
    }


def confirm_trade_direction(decision, confirmation):
    decision = str(decision).strip().upper()

    if not isinstance(confirmation, dict):
        return {
            "approved": False,
            "reason": "Market confirmation is invalid.",
        }

    if not confirmation.get("confirmed"):
        return {
            "approved": False,
            "reason": "Broader market direction is not confirmed.",
        }

    direction = confirmation.get("direction")

    if decision == "LONG" and direction == "BULLISH":
        return {
            "approved": True,
            "reason": "SPY and QQQ confirm bullish direction.",
        }

    if decision == "SHORT" and direction == "BEARISH":
        return {
            "approved": True,
            "reason": "SPY and QQQ confirm bearish direction.",
        }

    return {
        "approved": False,
        "reason": "Trade direction conflicts with broader market confirmation.",
    }
