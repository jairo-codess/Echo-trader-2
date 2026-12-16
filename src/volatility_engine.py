
# Commit message: Upgrade volatility intelligence and trade filtering

import math
import pandas as pd


DEFAULT_PERIOD = 14
DEFAULT_LOOKBACK = 100

EXTREME_VOLATILITY = 90
ELEVATED_VOLATILITY = 75
LOW_VOLATILITY = 25


def _finite(value):
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def analyze_volatility(
    df,
    period=DEFAULT_PERIOD,
    lookback=DEFAULT_LOOKBACK,
):
    unavailable = {
        "available": False,
        "status": "UNAVAILABLE",
        "atr": None,
        "atr_percent": None,
        "atr_percentile": None,
        "observations": 0,
        "reason": "Volatility data unavailable.",
    }

    if not isinstance(period, int) or isinstance(period, bool):
        return unavailable

    if not isinstance(lookback, int) or isinstance(lookback, bool):
        return unavailable

    if period < 2 or lookback < period:
        return unavailable

    if df is None or not isinstance(df, pd.DataFrame):
        return unavailable

    required = {"high", "low", "close"}

    if not required.issubset(df.columns):
        return unavailable

    if len(df) < period + 2:
        return unavailable

    try:
        data = df[["high", "low", "close"]].copy()

        for column in required:
            data[column] = pd.to_numeric(
                data[column],
                errors="coerce",
            )

        data = data.replace([float("inf"), -float("inf")], float("nan"))
        data = data.dropna()

        if len(data) < period + 2:
            return unavailable

        if (
            (data["high"] < data["low"]).any()
            or (data["close"] <= 0).any()
        ):
            return unavailable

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

        atr = atr.dropna()

        if len(atr) < 2:
            return unavailable

        current_atr = float(atr.iloc[-1])
        current_price = float(data["close"].iloc[-1])

        if not _finite(current_atr) or not _finite(current_price):
            return unavailable

        if current_atr < 0 or current_price <= 0:
            return unavailable

        atr_percent = (current_atr / current_price) * 100

        reference = atr.tail(lookback)

        percentile = (
            (reference <= current_atr).sum()
            / len(reference)
        ) * 100

        if not _finite(atr_percent) or not _finite(percentile):
            return unavailable

        if percentile >= EXTREME_VOLATILITY:
            status = "EXTREME"
        elif percentile >= ELEVATED_VOLATILITY:
            status = "ELEVATED"
        elif percentile <= LOW_VOLATILITY:
            status = "LOW"
        else:
            status = "NORMAL"

        return {
            "available": True,
            "status": status,
            "atr": round(current_atr, 6),
            "atr_percent": round(atr_percent, 4),
            "atr_percentile": round(percentile, 2),
            "observations": len(reference),
            "reason": f"Volatility classified as {status}.",
        }

    except Exception:
        return unavailable


def volatility_trade_filter(volatility):
    if not isinstance(volatility, dict):
        return {
            "approved": False,
            "reason": "Invalid volatility analysis.",
        }

    if not volatility.get("available"):
        return {
            "approved": False,
            "reason": "Volatility analysis unavailable.",
        }

    status = volatility.get("status")

    if status == "EXTREME":
        return {
            "approved": False,
            "reason": "Extreme volatility detected.",
        }

    if status == "ELEVATED":
        return {
            "approved": False,
            "reason": "Elevated volatility blocks new opportunities.",
        }

    if status not in ("LOW", "NORMAL"):
        return {
            "approved": False,
            "reason": "Volatility status is unrecognized.",
        }

    return {
        "approved": True,
        "reason": f"Volatility acceptable: {status}.",
    }
