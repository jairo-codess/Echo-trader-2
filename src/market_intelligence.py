
from datetime import datetime, timedelta, timezone

import pandas as pd

from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.data.enums import DataFeed
from alpaca.common.enums import Sort

from src.config import ALPACA_API_KEY, ALPACA_SECRET_KEY
from src.market_status import get_market_status


WATCHLIST = ["NVDA", "TSLA", "AMD", "MU", "ORCL", "INTC"]


def get_market_client():
    if not ALPACA_API_KEY or not ALPACA_SECRET_KEY:
        raise ValueError("Alpaca credentials are missing.")

    return StockHistoricalDataClient(
        ALPACA_API_KEY,
        ALPACA_SECRET_KEY
    )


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

    latest_time = df.index[-1]

    if latest_time.tzinfo is None:
        latest_time = latest_time.tz_localize("UTC")

    latest_time = latest_time.to_pydatetime()
    now = datetime.now(timezone.utc)

    if latest_time > now + timedelta(minutes=1):
        raise ValueError(
            f"Future-dated market data rejected for {symbol}."
        )

    age = now - latest_time
    session = market_status["session"]

    if session == "REGULAR":
        max_age = timedelta(minutes=5)

    elif session == "PRE-MARKET":
        # Previous-session closing data is normal overnight.
        max_age = timedelta(hours=72)

    elif session == "AFTER-HOURS":
        max_age = timedelta(hours=3)

    elif session == "CLOSED":
        max_age = timedelta(days=7)

    else:
        raise ValueError(
            "Market status unknown. Data rejected."
        )

    if age > max_age:
        raise ValueError(
            f"Stale market data for {symbol}. "
            f"Latest candle: {latest_time}. "
            f"Data age: {age}. "
            f"Market session: {session}"
        )

    # During regular hours, old-session data is never accepted.
    if session == "REGULAR":
        last_session_date = market_status.get(
            "last_session_date"
        )

        if last_session_date:
            candle_date = latest_time.astimezone(
                timezone.utc
            ).date()

            expected_date = datetime.fromisoformat(
                str(last_session_date)
            ).date()

            if candle_date != expected_date:
                raise ValueError(
                    f"Data is not from the current trading session "
                    f"for {symbol}."
                )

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

    volume_confirmed = (
        pd.notna(latest["volume_average"])
        and latest["volume"] > latest["volume_average"]
    )

    agreement = max(
        bullish_votes,
        bearish_votes
    ) * 25

    # No directional signals outside regular market hours.
    if market_status["session"] != "REGULAR":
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
        "volume_confirmed": bool(volume_confirmed),
        "decision": decision,
        "confidence": int(agreement),
        "timestamp": str(df.index[-1]),
        "market_session": market_status["session"],
    }


def scan_watchlist():
    results = []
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
                "market_session": market_status["session"],
            })

    return results
