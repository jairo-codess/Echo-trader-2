
from datetime import datetime, timedelta, timezone

import pandas as pd
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.data.enums import DataFeed

from src.config import ALPACA_API_KEY, ALPACA_SECRET_KEY


WATCHLIST = ["NVDA", "TSLA", "AMD", "MU", "ORCL", "INTC"]


def get_market_client():
    if not ALPACA_API_KEY or not ALPACA_SECRET_KEY:
        raise ValueError("Alpaca credentials are missing.")

    return StockHistoricalDataClient(
        ALPACA_API_KEY,
        ALPACA_SECRET_KEY
    )


def get_stock_data(symbol):
    client = get_market_client()

    request = StockBarsRequest(
        symbol_or_symbols=symbol,
        timeframe=TimeFrame.Minute,
        start=datetime.now(timezone.utc) - timedelta(days=5),
        end=datetime.now(timezone.utc),
        limit=500,
        feed=DataFeed.IEX
    )

    response = client.get_stock_bars(request)
    df = response.df

    if df.empty:
        raise ValueError(f"No market data returned for {symbol}")

    if isinstance(df.index, pd.MultiIndex):
        df = df.xs(symbol, level="symbol")

    df = df.sort_index().copy()

    return df


def calculate_indicators(df):
    df = df.copy()

    df["ema_9"] = df["close"].ewm(
        span=9, adjust=False
    ).mean()

    df["ema_21"] = df["close"].ewm(
        span=21, adjust=False
    ).mean()

    delta = df["close"].diff()

    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)

    avg_gain = gains.ewm(
        alpha=1/14, adjust=False, min_periods=14
    ).mean()

    avg_loss = losses.ewm(
        alpha=1/14, adjust=False, min_periods=14
    ).mean()

    rs = avg_gain / avg_loss.replace(0, float("nan"))
    df["rsi"] = 100 - (100 / (1 + rs))
    df["rsi"] = df["rsi"].fillna(50)

    ema_12 = df["close"].ewm(
        span=12, adjust=False
    ).mean()

    ema_26 = df["close"].ewm(
        span=26, adjust=False
    ).mean()

    df["macd"] = ema_12 - ema_26

    df["macd_signal"] = df["macd"].ewm(
        span=9, adjust=False
    ).mean()

    df["volume_average"] = df["volume"].rolling(
        20
    ).mean()

    return df


def analyze_stock(symbol):
    df = get_stock_data(symbol)

    if len(df) < 50:
        raise ValueError("Not enough candles for analysis.")

    df = calculate_indicators(df)

    latest = df.iloc[-1]

    bullish_votes = 0
    bearish_votes = 0

    if latest["ema_9"] > latest["ema_21"]:
        bullish_votes += 1
    else:
        bearish_votes += 1

    if latest["macd"] > latest["macd_signal"]:
        bullish_votes += 1
    else:
        bearish_votes += 1

    if 50 < latest["rsi"] < 75:
        bullish_votes += 1
    elif 25 < latest["rsi"] < 50:
        bearish_votes += 1

    volume_confirmed = (
        pd.notna(latest["volume_average"])
        and latest["volume"] > latest["volume_average"]
    )

    if bullish_votes >= 3 and volume_confirmed:
        decision = "LONG"
        confidence = bullish_votes * 25

    elif bearish_votes >= 3 and volume_confirmed:
        decision = "SHORT"
        confidence = bearish_votes * 25

    else:
        decision = "NO TRADE"
        confidence = max(bullish_votes, bearish_votes) * 25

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
        "confidence": int(confidence),
        "timestamp": str(df.index[-1])
    }


def scan_watchlist():
    results = []

    for symbol in WATCHLIST:
        try:
            results.append(analyze_stock(symbol))
        except Exception as error:
            results.append({
                "symbol": symbol,
                "decision": "UNAVAILABLE",
                "error": str(error)
            })

    return results
