
import math
import pandas as pd


def analyze_volatility(df, period=14, lookback=100):
    if df is None or len(df) < period + 2:
        return {
            "available": False,
            "status": "UNAVAILABLE",
            "reason": "Not enough candles to calculate volatility.",
        }

    required_columns = {"high", "low", "close"}

    if not required_columns.issubset(df.columns):
        return {
            "available": False,
            "status": "UNAVAILABLE",
            "reason": "Required price columns are missing.",
        }

    data = df.copy()

    for column in ["high", "low", "close"]:
        data[column] = pd.to_numeric(data[column], errors="coerce")

    previous_close = data["close"].shift(1)

    true_range = pd.concat(
        [
            data["high"] - data["low"],
            (data["high"] - previous_close).abs(),
            (data["low"] - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    atr = true_range.ewm(
        alpha=1 / period,
        adjust=False,
        min_periods=period,
    ).mean()

    valid_atr = atr.dropna()

    if len(valid_atr) < 2:
        return {
            "available": False,
            "status": "UNAVAILABLE",
            "reason": "ATR calculation did not produce enough valid values.",
        }

    current_atr = float(valid_atr.iloc[-1])
    current_price = float(data["close"].iloc[-1])

    if (
        not math.isfinite(current_atr)
        or not math.isfinite(current_price)
        or current_atr < 0
        or current_price <= 0
    ):
        return {
            "available": False,
            "status": "UNAVAILABLE",
            "reason": "Invalid price or ATR values.",
        }

    atr_percent = (current_atr / current_price) * 100

    history = valid_atr.tail(lookback)
    percentile = float((history <= current_atr).mean() * 100)

    if percentile >= 90:
        status = "EXTREME"
    elif percentile >= 75:
        status = "ELEVATED"
    elif percentile <= 25:
        status = "LOW"
    else:
        status = "NORMAL"

    return {
        "available": True,
        "status": status,
        "atr": round(current_atr, 4),
        "atr_percent": round(atr_percent, 4),
        "atr_percentile": round(percentile, 2),
        "observations": len(history),
        "reason": f"Volatility is classified as {status}.",
    }


def volatility_trade_filter(volatility):
    if not volatility or not volatility.get("available", False):
        return False, "Volatility data is unavailable."

    status = volatility.get("status", "UNAVAILABLE")

    if status == "EXTREME":
        return False, "Extreme volatility: new trades blocked."

    if status == "ELEVATED":
        return False, "Elevated volatility: new trades blocked."

    if status not in ("LOW", "NORMAL"):
        return False, "Volatility status is not approved."

    return True, f"Volatility check passed: {status}."
