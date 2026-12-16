
from datetime import datetime, timedelta, timezone
import math

import pandas as pd

from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
from alpaca.data.enums import DataFeed

from src.config import ALPACA_API_KEY, ALPACA_SECRET_KEY


# ---------------------------------------------
# BACKTEST DATA SETTINGS
# ---------------------------------------------

DEFAULT_LOOKBACK_DAYS = 365
MAX_LOOKBACK_DAYS = 730

SUPPORTED_TIMEFRAMES = {
    "15Min": TimeFrame(15, TimeFrameUnit.Minute),
    "1Hour": TimeFrame.Hour,
    "1Day": TimeFrame.Day,
}


# ---------------------------------------------
# CLIENT
# ---------------------------------------------

def get_historical_client():
    if not ALPACA_API_KEY or not ALPACA_SECRET_KEY:
        raise ValueError("Alpaca API credentials are missing.")

    return StockHistoricalDataClient(
        ALPACA_API_KEY,
        ALPACA_SECRET_KEY,
    )


# ---------------------------------------------
# VALIDATION
# ---------------------------------------------

def validate_request(symbol, days, timeframe):
    symbol = str(symbol).strip().upper()

    if not symbol or len(symbol) > 15:
        raise ValueError("Invalid stock symbol.")

    if not symbol.replace(".", "").replace("-", "").isalnum():
        raise ValueError("Invalid stock symbol format.")

    if isinstance(days, bool) or not isinstance(days, int):
        raise ValueError("Lookback days must be an integer.")

    if not 1 <= days <= MAX_LOOKBACK_DAYS:
        raise ValueError(
            f"Lookback must be between 1 and {MAX_LOOKBACK_DAYS} days."
        )

    if timeframe not in SUPPORTED_TIMEFRAMES:
        raise ValueError("Unsupported historical timeframe.")

    return symbol


# ---------------------------------------------
# FETCH HISTORICAL BARS
# ---------------------------------------------

def fetch_historical_bars(
    symbol,
    days=DEFAULT_LOOKBACK_DAYS,
    timeframe="1Day",
):
    """
    Retrieves historical IEX candles from Alpaca.

    Returns:
        {
            "status": "SUCCESS" or "ERROR",
            "symbol": str,
            "timeframe": str,
            "bars": DataFrame,
            "bar_count": int,
            "error": str or None
        }

    This function only retrieves market data.
    It never submits orders.
    """

    try:
        symbol = validate_request(
            symbol,
            days,
            timeframe,
        )

        end = datetime.now(timezone.utc)
        start = end - timedelta(days=days)

        client = get_historical_client()

        request = StockBarsRequest(
            symbol_or_symbols=[symbol],
            timeframe=SUPPORTED_TIMEFRAMES[timeframe],
            start=start,
            end=end,
            feed=DataFeed.IEX,
        )

        response = client.get_stock_bars(request)

        bars = response.df

        if bars is None or bars.empty:
            raise ValueError("Alpaca returned no historical candles.")

        # Alpaca commonly returns a MultiIndex:
        # symbol, timestamp.
        if isinstance(bars.index, pd.MultiIndex):
            if symbol not in bars.index.get_level_values(0):
                raise ValueError("Requested symbol was not returned.")

            bars = bars.xs(
                symbol,
                level=0,
            )

        bars = bars.copy()

        bars.index.name = "timestamp"
        bars = bars.reset_index()

        bars.columns = [
            str(column).lower()
            for column in bars.columns
        ]

        required = [
            "timestamp",
            "open",
            "high",
            "low",
            "close",
            "volume",
        ]

        missing = [
            column
            for column in required
            if column not in bars.columns
        ]

        if missing:
            raise ValueError(
                "Historical response missing columns: "
                + ", ".join(missing)
            )

        bars["timestamp"] = pd.to_datetime(
            bars["timestamp"],
            utc=True,
            errors="coerce",
        )

        for column in ["open", "high", "low", "close", "volume"]:
            bars[column] = pd.to_numeric(
                bars[column],
                errors="coerce",
            )

        bars = bars.dropna(
            subset=required
        )

        bars = bars.sort_values(
            "timestamp"
        ).reset_index(drop=True)

        if len(bars) < 30:
            raise ValueError(
                "Fewer than 30 valid historical candles were returned."
            )

        if not bars["timestamp"].is_monotonic_increasing:
            raise ValueError("Historical timestamps are not ordered.")

        if bars["timestamp"].duplicated().any():
            raise ValueError("Duplicate historical timestamps detected.")

        return {
            "status": "SUCCESS",
            "symbol": symbol,
            "timeframe": timeframe,
            "bars": bars,
            "bar_count": len(bars),
            "start": bars["timestamp"].iloc[0].isoformat(),
            "end": bars["timestamp"].iloc[-1].isoformat(),
            "feed": "IEX",
            "error": None,
            "execution_enabled": False,
        }

    except Exception as error:
        return {
            "status": "ERROR",
            "symbol": str(symbol).upper(),
            "timeframe": timeframe,
            "bars": pd.DataFrame(),
            "bar_count": 0,
            "error": str(error),
            "execution_enabled": False,
        }


# ---------------------------------------------
# MULTI-STOCK HISTORY
# ---------------------------------------------

def fetch_watchlist_history(
    symbols,
    days=DEFAULT_LOOKBACK_DAYS,
    timeframe="1Day",
):
    """
    Retrieves historical data for multiple symbols.

    Returns a dictionary keyed by stock symbol.
    Each symbol has its own independent result.
    """

    if not isinstance(symbols, (list, tuple)):
        raise ValueError("Symbols must be a list or tuple.")

    results = {}

    for symbol in symbols:
        normalized = str(symbol).strip().upper()

        if not normalized:
            continue

        if normalized in results:
            continue

        results[normalized] = fetch_historical_bars(
            normalized,
            days=days,
            timeframe=timeframe,
        )

    successful = sum(
        1
        for result in results.values()
        if result["status"] == "SUCCESS"
    )

    return {
        "status": (
            "SUCCESS"
            if successful == len(results) and successful > 0
            else "PARTIAL"
            if successful > 0
            else "FAILED"
        ),
        "symbols_requested": len(results),
        "symbols_loaded": successful,
        "results": results,
        "execution_enabled": False,
    }
