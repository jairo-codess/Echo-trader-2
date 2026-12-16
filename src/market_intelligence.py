
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.data.enums import DataFeed
from alpaca.common.enums import Sort

from src.config import ALPACA_API_KEY, ALPACA_SECRET_KEY
from src.market_status import get_market_status


WATCHLIST = ["NVDA", "TSLA", "AMD", "MU", "ORCL", "INTC"]

EASTERN = ZoneInfo("America/New_York")


def get_market_client():
    if not ALPACA_API_KEY or not ALPACA_SECRET_KEY:
        raise ValueError("Alpaca credentials are missing.")

    return StockHistoricalDataClient(
        ALPACA_API_KEY,
        ALPACA_SECRET_KEY
    )


def format_age(age):
    seconds = max(0, int(age.total_seconds()))

    if seconds < 60:
        return f"{seconds} sec"

    if seconds < 3600:
        return f"{seconds // 60} min"

    hours = seconds // 3600
    minutes = (seconds % 3600) // 60

    if hours < 24:
        return f"{hours} hr {minutes} min"

    days = seconds // 86400
    return f"{days} day(s)"


def classify_data(latest_time, now, market_status):
    age = now - latest_time
    session = market_status.get("session", "UNKNOWN")

    if age < timedelta(0):
        return "INVALID", age

    if session == "REGULAR":
        if age <= timedelta(minutes=2):
            return "LIVE", age

        if age <= timedelta(minutes=10):
            return "DELAYED", age

        return "STALE", age

    if session == "PRE-MARKET":
        local_candle_date = latest_time.astimezone(EASTERN).date()

        if (
            local_candle_date == now.astimezone(EASTERN).date()
            and age <= timedelta(minutes=15)
        ):
            return "PRE-MARKET DATA", age

        if age <= timedelta(days=7):
            return "LAST SESSION", age

        return "STALE", age

    if session == "AFTER-HOURS":
        local_candle_date = latest_time.astimezone(EASTERN).date()

        if (
            local_candle_date == now.astimezone(EASTERN).date()
            and age <= timedelta(minutes=10)
        ):
            return "AFTER-HOURS DATA", age

        if age <= timedelta(days=7):
            return "LAST SESSION", age

        return "STALE", age

    if session == "CLOSED":
        if age <= timedelta(days=7):
            return "LAST SESSION", age

        return "STALE", age

    return "UNKNOWN", age


def get_stock_data(symbol, market_status):
    client = get_market_client()

    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(days=10)

    request = StockBarsRequest(
        symbol_or_symbols=symbol,
        timeframe=TimeFrame.Minute,
        start=start_time,
        end=end_time,
        limit=500,
        sort=Sort.DESC,
        feed=DataFeed.IEX
    )

    response = client.get_stock_bars(request)
    df = response.df

    if df.empty:
        raise ValueError(f"No market data returned for {symbol}")

    if isinstance(df.index, pd.MultiIndex):
        df = df.xs(symbol, level="symbol")

    df = df.sort_index().copy()

    if len(df) < 50:
        raise ValueError(
            f"Not enough candles for {symbol}: {len(df)}"
        )

    latest_time = pd.Timestamp(df.index[-1])

    if latest_time.tzinfo is None:
        latest_time = latest_time.tz_localize("UTC")

    latest_time = latest_time.to_pydatetime()
    now = datetime.now(timezone.utc)

    if latest_time > now + timedelta(minutes=1):
        raise ValueError(
            f"Future-dated market data rejected for {symbol}."
        )

    data_status, age = classify_data(
        latest_time,
        now,
        market_status
    )

    if data_status in ("INVALID", "UNKNOWN"):
        raise ValueError(
            f"Data quality could not be verified for {symbol}."
        )

    if data_status == "STALE" and market_status.get("session") == "REGULAR":
        raise ValueError(
            f"Stale market data for {symbol}. "
            f"Last candle: {latest_time}."
        )

    df.attrs["data_status"] = data_status
    df.attrs["candle_age"] = format_age(age)
    df.attrs["candle_age_seconds"] = int(age.total_seconds())
    df.attrs["latest_timestamp"] = latest_time.isoformat()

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

    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)

    avg_gain = gains.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14
    ).mean()

    avg_loss = losses.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14
    ).mean()

    rs = avg_gain / avg_loss.replace(
        0,
        float("nan")
    )

    df["rsi"] = 100 - (100 / (1 + rs))
    df["rsi"] = df["rsi"].fillna(50)

    ema_12 = df["close"].ewm(
        span=12,
        adjust=False
    ).mean()

    ema_26 = df["close"].ewm(
        span=26,
        adjust=False
    ).mean()

    df["macd"] = ema_12 - ema_26

    df["macd_signal"] = df["macd"].ewm(
        span=9,
        adjust=False
    ).mean()

    df["volume_average"] = df["volume"].rolling(
        20
    ).mean()

    return df


def analyze_stock(symbol, market_status):
    df = get_stock_data(symbol, market_status)

    data_status = df.attrs["data_status"]
    candle_age = df.attrs["candle_age"]
    candle_age_seconds = df.attrs["candle_age_seconds"]
    latest_timestamp = df.attrs["latest_timestamp"]

    df = calculate_indicators(df)
    latest = df.iloc[-1]

    bullish_votes = 0
    bearish_votes = 0

    if latest["ema_9"] > latest["ema_21"]:
        bullish_votes += 1
    elif latest["ema_9"] < latest["ema_21"]:
        bearish_votes += 1

    if latest["macd"] > latest["macd_signal"]:
        bullish_votes += 1
    elif latest["macd"] < latest["macd_signal"]:
        bearish_votes += 1

    if 50 < latest["rsi"] < 75:
        bullish_votes += 1
    elif 25 < latest["rsi"] < 50:
        bearish_votes += 1

    volume_average = latest["volume_average"]

    volume_confirmed = (
        pd.notna(volume_average)
        and volume_average > 0
        and latest["volume"] > volume_average
    )

    volume_ratio = (
        float(latest["volume"] / volume_average)
        if pd.notna(volume_average) and volume_average > 0
        else 0.0
    )

    agreement = max(
        bullish_votes,
        bearish_votes
    ) * 25

    # A directional signal requires a recent candle,
    # a regular session, and volume confirmation.
    if market_status.get("session") != "REGULAR":
        decision = "NO TRADE"

    elif data_status != "LIVE":
        decision = "NO TRADE"

    elif bullish_votes == 3 and volume_confirmed:
        decision = "LONG"

    elif bearish_votes == 3 and volume_confirmed:
        decision = "SHORT"

    else:
        decision = "NO TRADE"

    return {
        "symbol": symbol,
        "price": float(latest["close"]),
        "ema_9": float(latest["ema_9"]),
        "ema_21": float(latest["ema_21"]),
        "rsi": float(latest["rsi"]),
        "macd": float(latest["macd"]),
        "volume": int(latest["volume"]),
        "volume_average": (
            float(volume_average)
            if pd.notna(volume_average)
            else 0.0
        ),
        "volume_ratio": volume_ratio,
        "volume_confirmed": bool(volume_confirmed),
        "decision": decision,
        "confidence": int(agreement),
        "timestamp": latest_timestamp,
        "candle_age": candle_age,
        "candle_age_seconds": candle_age_seconds,
        "data_status": data_status,
        "market_session": market_status["session"],
    }


def scan_watchlist(market_status=None):
    results = []

    if market_status is None:
        market_status = get_market_status()

    for symbol in WATCHLIST:
        try:
            results.append(
                analyze_stock(symbol, market_status)
            )

        except Exception as error:
            results.append({
                "symbol": symbol,
                "decision": "UNAVAILABLE",
                "confidence": 0,
                "error": str(error),
                "data_status": "UNAVAILABLE",
                "market_session": market_status.get(
                    "session", "UNKNOWN"
                ),
            })

    return results
