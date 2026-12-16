
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.data.enums import DataFeed

from src.config import ALPACA_API_KEY, ALPACA_SECRET_KEY
from src.market_status import get_market_status


WATCHLIST = [
    "NVDA",
    "TSLA",
    "AMD",
    "MU",
    "ORCL",
    "INTC",
]

EASTERN = ZoneInfo("America/New_York")


def format_age(seconds):
    if seconds < 60:
        return f"{int(seconds)} seconds"
    if seconds < 3600:
        return f"{int(seconds / 60)} minutes"
    if seconds < 86400:
        return f"{int(seconds / 3600)} hours"
    return f"{int(seconds / 86400)} days"


def classify_data(timestamp, session):
    now = datetime.now(timezone.utc)

    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)

    age_seconds = max(
        0,
        (now - timestamp.astimezone(timezone.utc)).total_seconds()
    )

    same_trading_date = (
        timestamp.astimezone(EASTERN).date()
        == now.astimezone(EASTERN).date()
    )

    if session == "REGULAR":
        if age_seconds <= 120:
            status = "LIVE"
        elif age_seconds <= 600:
            status = "DELAYED"
        else:
            status = "STALE"

    elif session == "PRE-MARKET":
        if same_trading_date and age_seconds <= 900:
            status = "PRE-MARKET DATA"
        elif age_seconds <= 604800:
            status = "LAST SESSION"
        else:
            status = "STALE"

    elif session == "AFTER-HOURS":
        if same_trading_date and age_seconds <= 600:
            status = "AFTER-HOURS DATA"
        elif age_seconds <= 604800:
            status = "LAST SESSION"
        else:
            status = "STALE"

    else:
        if age_seconds <= 604800:
            status = "LAST SESSION"
        else:
            status = "STALE"

    return {
        "data_status": status,
        "candle_age": format_age(age_seconds),
        "candle_age_seconds": age_seconds,
        "latest_timestamp": timestamp.isoformat(),
    }


def get_stock_data(symbol, market_status):
    if not ALPACA_API_KEY or not ALPACA_SECRET_KEY:
        raise ValueError("Alpaca credentials are missing.")

    client = StockHistoricalDataClient(
        ALPACA_API_KEY,
        ALPACA_SECRET_KEY
    )

    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(days=10)

    request = StockBarsRequest(
        symbol_or_symbols=symbol,
        timeframe=TimeFrame.Minute,
        start=start_time,
        end=end_time,
        limit=10000,
        feed=DataFeed.IEX,
    )

    bars = client.get_stock_bars(request)
    df = bars.df

    if df.empty:
        raise ValueError("No market data returned.")

    if isinstance(df.index, pd.MultiIndex):
        try:
            df = df.xs(symbol, level="symbol")
        except KeyError:
            raise ValueError(f"No data found for {symbol}.")

    df = df.sort_index()

    if len(df) < 50:
        raise ValueError(
            f"Not enough candles for analysis: {len(df)} found."
        )

    latest_timestamp = df.index[-1]

    data_info = classify_data(
        latest_timestamp.to_pydatetime(),
        market_status.get("session", "UNKNOWN")
    )

    df = calculate_indicators(df)
    df.attrs.update(data_info)

    return df


def calculate_indicators(df):
    df = df.copy()

    df["ema_9"] = df["close"].ewm(
        span=9,
        adjust=False
    ).mean()

    df["ema_21"] = df["close"].ewm(
        span=21,
        adjust=False
    ).mean()

    delta = df["close"].diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    average_gain = gain.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14
    ).mean()

    average_loss = loss.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14
    ).mean()

    rs = average_gain / average_loss.replace(
        0,
        float("nan")
    )

    df["rsi"] = 100 - (100 / (1 + rs))

    df["macd"] = (
        df["close"].ewm(
            span=12,
            adjust=False
        ).mean()
        -
        df["close"].ewm(
            span=26,
            adjust=False
        ).mean()
    )

    df["macd_signal"] = df["macd"].ewm(
        span=9,
        adjust=False
    ).mean()

    df["volume_avg"] = df["volume"].rolling(
        window=20
    ).mean()

    df["volume_ratio"] = (
        df["volume"]
        / df["volume_avg"].replace(0, float("nan"))
    )

    return df


def analyze_stock(symbol, market_status):
    try:
        df = get_stock_data(symbol, market_status)

        latest = df.iloc[-1]

        data_status = df.attrs.get(
            "data_status",
            "UNKNOWN"
        )

        candle_age = df.attrs.get(
            "candle_age",
            "Unknown"
        )

        latest_timestamp = df.attrs.get(
            "latest_timestamp",
            "Unknown"
        )

        price = float(latest["close"])
        ema_9 = float(latest["ema_9"])
        ema_21 = float(latest["ema_21"])
        rsi = float(latest["rsi"])
        macd = float(latest["macd"])
        macd_signal = float(latest["macd_signal"])
        volume = float(latest["volume"])
        volume_avg = float(latest["volume_avg"])
        volume_ratio = float(latest["volume_ratio"])

        bullish_votes = 0
        bearish_votes = 0

        if ema_9 > ema_21:
            bullish_votes += 1
        elif ema_9 < ema_21:
            bearish_votes += 1

        if rsi > 50:
            bullish_votes += 1
        elif rsi < 50:
            bearish_votes += 1

        if macd > macd_signal:
            bullish_votes += 1
        elif macd < macd_signal:
            bearish_votes += 1

        volume_confirmed = (
            pd.notna(volume_ratio)
            and volume_ratio >= 1.0
        )

        confidence = (
            max(bullish_votes, bearish_votes) / 3
        ) * 100

        decision = "NO TRADE"

        if (
            market_status.get("session") == "REGULAR"
            and data_status == "LIVE"
            and bullish_votes == 3
            and volume_confirmed
        ):
            decision = "LONG"

        elif (
            market_status.get("session") == "REGULAR"
            and data_status == "LIVE"
            and bearish_votes == 3
            and volume_confirmed
        ):
            decision = "SHORT"

        return {
            "symbol": symbol,
            "decision": decision,
            "price": price,
            "ema_9": ema_9,
            "ema_21": ema_21,
            "rsi": rsi,
            "macd": macd,
            "macd_signal": macd_signal,
            "volume": volume,
            "volume_avg": volume_avg,
            "volume_ratio": volume_ratio,
            "volume_confirmed": volume_confirmed,
            "bullish_votes": bullish_votes,
            "bearish_votes": bearish_votes,
            "confidence": round(confidence, 1),
            "data_status": data_status,
            "candle_age": candle_age,
            "latest_timestamp": latest_timestamp,
            "timestamp": latest_timestamp,
            "message": "Analysis completed.",
        }

    except Exception as error:
        return {
            "symbol": symbol,
            "decision": "UNAVAILABLE",
            "data_status": "UNAVAILABLE",
            "confidence": 0,
            "timestamp": "Unavailable",
            "latest_timestamp": "Unavailable",
            "message": str(error),
        }


def scan_watchlist(market_status=None):
    if market_status is None:
        market_status = get_market_status()

    results = []

    for symbol in WATCHLIST:
        results.append(
            analyze_stock(symbol, market_status)
        )

    return results
