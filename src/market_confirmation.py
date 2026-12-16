
from src.market_intelligence import get_stock_data


MARKET_SYMBOLS = ["SPY", "QQQ"]


def analyze_market_symbol(symbol, market_status):
    try:
        df = get_stock_data(symbol, market_status)

        if df is None or len(df) < 30:
            return {
                "symbol": symbol,
                "direction": "UNCONFIRMED",
                "eligible": False,
                "reason": "Not enough market data.",
            }

        diagnostics = getattr(df, "attrs", {})
        feed_used = diagnostics.get("feed_used")
        data_status = diagnostics.get("data_status")

        if feed_used != "IEX" or data_status != "LIVE":
            return {
                "symbol": symbol,
                "direction": "UNCONFIRMED",
                "eligible": False,
                "reason": "Requires live IEX market data.",
            }

        latest = df.iloc[-1]

        ema_9 = float(latest["ema_9"])
        ema_21 = float(latest["ema_21"])

        if ema_9 > ema_21:
            direction = "BULLISH"
        elif ema_9 < ema_21:
            direction = "BEARISH"
        else:
            direction = "NEUTRAL"

        return {
            "symbol": symbol,
            "direction": direction,
            "eligible": True,
            "reason": "Live market trend evaluated.",
        }

    except Exception as error:
        return {
            "symbol": symbol,
            "direction": "UNCONFIRMED",
            "eligible": False,
            "reason": f"Market check failed: {error}",
        }


def analyze_market_confirmation(market_status):
    results = [
        analyze_market_symbol(symbol, market_status)
        for symbol in MARKET_SYMBOLS
    ]

    eligible = all(item["eligible"] for item in results)

    if not eligible:
        regime = "UNCONFIRMED"
        reason = "Both SPY and QQQ need eligible live data."

    else:
        directions = [item["direction"] for item in results]

        if directions == ["BULLISH", "BULLISH"]:
            regime = "BULLISH"
            reason = "SPY and QQQ both confirm bullish direction."

        elif directions == ["BEARISH", "BEARISH"]:
            regime = "BEARISH"
            reason = "SPY and QQQ both confirm bearish direction."

        else:
            regime = "MIXED"
            reason = "SPY and QQQ do not agree."

    return {
        "regime": regime,
        "eligible": eligible,
        "reason": reason,
        "symbols": results,
    }


def confirm_trade_direction(decision, confirmation):
    decision = str(decision).upper()
    regime = confirmation.get("regime", "UNCONFIRMED")

    if not confirmation.get("eligible", False):
        return False, "Market confirmation is unavailable."

    if decision == "LONG" and regime == "BULLISH":
        return True, "Broader market confirms LONG direction."

    if decision == "SHORT" and regime == "BEARISH":
        return True, "Broader market confirms SHORT direction."

    return False, "Broader market does not confirm this trade direction."
