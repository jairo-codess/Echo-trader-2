
# Commit message: Integrate volatility into market scanner

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.data.enums import DataFeed

from src.config import ALPACA_API_KEY, ALPACA_SECRET_KEY
from src.market_status import get_market_status
from src.volatility_engine import analyze_volatility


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


def fetch_bars(client, symbol, start_time, end_time, feed):
    request = StockBarsRequest(
        symbol_or_symbols=symbol,
        timeframe=TimeFrame.Minute,
        start=start_time,
        end=end_time,
        limit=10000,
        feed=feed,
    )

    bars = client.get_stock_bars(request)
    df = bars.df

    if df.empty:
        return pd.DataFrame()

    if isinstance(df.index, pd.MultiIndex):
        try:
            df = df.xs(symbol, level="symbol")
        except KeyError:
            return pd.DataFrame()

    return df.sort_index()


def classify_data(timestamp, session, feed_used):
    now = datetime.now(timezone.utc)

    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)

    age_seconds = (
        now - timestamp.astimezone(timezone.utc)
    ).total_seconds()

    if age_seconds < -5:
        return {
            "data_status": "INVALID",
            "candle_age": "Future timestamp",
            "candle_age_seconds": age_seconds,
            "latest_timestamp": timestamp.isoformat(),
            "feed_used": feed_used,
        }

    age_seconds = max(0, age_seconds)

    same_trading_date = (
        timestamp.astimezone(EASTERN).date()
        == now.astimezone(EASTERN).date()
    )

    if feed_used == "SIP (15-minute delayed)":

        if session == "REGULAR":
            if age_seconds <= 30 * 60:
                status = "DELAYED"
            else:
                status = "STALE"

        elif session == "PRE-MARKET":
            if same_trading_date and age_seconds <= 30 * 60:
                status = "PRE-MARKET DATA"
            elif age_seconds <= 7 * 86400:
                status = "LAST SESSION"
            else:
                status = "STALE"

        elif session == "AFTER-HOURS":
            if same_trading_date and age_seconds <= 30 * 60:
                status = "AFTER-HOURS DATA"
            elif age_seconds <= 7 * 86400:
                status = "LAST SESSION"
            else:
                status = "STALE"

        else:
            status = (
                "LAST SESSION"
                if age_seconds <= 7 * 86400
                else "STALE"
            )

    else:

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
            elif age_seconds <= 7 * 86400:
                status = "LAST SESSION"
            else:
                status = "STALE"

        elif session == "AFTER-HOURS":
            if same_trading_date and age_seconds <= 600:
                status = "AFTER-HOURS DATA"
            elif age_seconds <= 7 * 86400:
                status = "LAST SESSION"
            else:
                status = "STALE"

        else:
            status = (
                "LAST SESSION"
                if age_seconds <= 7 * 86400
                else "STALE"
            )

    return {
        "data_status": status,
        "candle_age": format_age(age_seconds),
        "candle_age_seconds": age_seconds,
        "latest_timestamp": timestamp.isoformat(),
        "feed_used": feed_used,
    }


def get_stock_data(symbol, market_status):

    if not ALPACA_API_KEY or not ALPACA_SECRET_KEY:
        raise ValueError("Alpaca credentials are missing.")

    client = StockHistoricalDataClient(
        ALPACA_API_KEY,
        ALPACA_SECRET_KEY
    )

    now = datetime.now(timezone.utc)
    start_time = now - timedelta(days=10)

    session = market_status.get("session", "UNKNOWN")

    iex_df = pd.DataFrame()
    iex_error = None
    iex_timestamp = None

    try:
        iex_df = fetch_bars(
            client,
            symbol,
            start_time,
            now,
            DataFeed.IEX
        )

        if iex_df.empty:
            iex_error = "IEX request succeeded but returned no candles."
        else:
            iex_timestamp = iex_df.index[-1].to_pydatetime()

    except Exception as error:
        iex_error = str(error)

    sip_df = pd.DataFrame()
    sip_error = None
    sip_timestamp = None

    sip_end_time = now - timedelta(minutes=16)

    try:
        sip_df = fetch_bars(
            client,
            symbol,
            start_time,
            sip_end_time,
            DataFeed.SIP
        )

        if sip_df.empty:
            sip_error = "SIP request succeeded but returned no candles."
        else:
            sip_timestamp = sip_df.index[-1].to_pydatetime()

    except Exception as error:
        sip_error = str(error)

    candidates = []

    if not iex_df.empty:
        candidates.append({
            "df": iex_df,
            "timestamp": iex_timestamp,
            "feed": "IEX",
            "priority": 1,
        })

    if not sip_df.empty:
        candidates.append({
            "df": sip_df,
            "timestamp": sip_timestamp,
            "feed": "SIP (15-minute delayed)",
            "priority": 0,
        })

    if not candidates:
        raise ValueError(
            f"No market data available for {symbol}. "
            f"IEX error: {iex_error}. "
            f"SIP error: {sip_error}."
        )

    selected = max(
        candidates,
        key=lambda item: (
            item["timestamp"],
            item["priority"]
        )
    )

    selected_df = selected["df"]
    feed_used = selected["feed"]

    if len(selected_df) < 50:
        raise ValueError(
            f"Not enough candles for analysis: "
            f"{len(selected_df)} found."
        )

    latest_timestamp = selected_df.index[-1].to_pydatetime()

    data_info = classify_data(
        latest_timestamp,
        session,
        feed_used
    )

    data_info.update({
        "iex_error": iex_error,
        "sip_error": sip_error,
        "iex_latest_timestamp": (
            iex_timestamp.isoformat()
            if iex_timestamp else None
        ),
        "sip_latest_timestamp": (
            sip_timestamp.isoformat()
            if sip_timestamp else None
        ),
        "feed_error": (
            " | ".join(
                item for item in [iex_error, sip_error]
                if item
            )
            or None
        ),
    })

    selected_df = calculate_indicators(selected_df)
    selected_df.attrs.update(data_info)

    return selected_df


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

    # Handle all-gain and all-loss periods.
    df.loc[
        (average_loss == 0) & (average_gain > 0),
        "rsi"
    ] = 100

    df.loc[
        (average_gain == 0) & (average_loss > 0),
        "rsi"
    ] = 0

    df.loc[
        (average_gain == 0) & (average_loss == 0),
        "rsi"
    ] = 50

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
        / df["volume_avg"].replace(
            0,
            float("nan")
        )
    )

    return df


def analyze_stock(symbol, market_status):

    try:
        df = get_stock_data(symbol, market_status)

        latest = df.iloc[-1]

        volatility = analyze_volatility(df)

        data_status = df.attrs.get("data_status", "UNKNOWN")
        candle_age = df.attrs.get("candle_age", "Unknown")
        latest_timestamp = df.attrs.get("latest_timestamp", "Unknown")
        feed_used = df.attrs.get("feed_used", "Unknown")

        iex_error = df.attrs.get("iex_error")
        sip_error = df.attrs.get("sip_error")

        iex_latest_timestamp = df.attrs.get("iex_latest_timestamp")
        sip_latest_timestamp = df.attrs.get("sip_latest_timestamp")
        feed_error = df.attrs.get("feed_error")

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

        market_is_regular = (
            market_status.get("session") == "REGULAR"
        )

        valid_feed = (
            feed_used == "IEX"
            and data_status == "LIVE"
        )

        if (
            market_is_regular
            and valid_feed
            and bullish_votes == 3
            and volume_confirmed
        ):
            decision = "LONG"

        elif (
            market_is_regular
            and valid_feed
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

            "volatility": volatility,

            "data_status": data_status,
            "candle_age": candle_age,
            "latest_timestamp": latest_timestamp,
            "timestamp": latest_timestamp,

            "feed_used": feed_used,

            "iex_error": iex_error,
            "sip_error": sip_error,
            "iex_latest_timestamp": iex_latest_timestamp,
            "sip_latest_timestamp": sip_latest_timestamp,
            "feed_error": feed_error,

            "message": f"Analysis completed using {feed_used}.",
        }

    except Exception as error:

        return {
            "symbol": symbol,
            "decision": "UNAVAILABLE",
            "data_status": "UNAVAILABLE",
            "confidence": 0,

            "volatility": {
                "available": False,
                "status": "UNAVAILABLE",
                "reason": "Market analysis failed.",
            },

            "timestamp": "Unavailable",
            "latest_timestamp": "Unavailable",
            "feed_used": "Unavailable",

            "iex_error": None,
            "sip_error": None,
            "iex_latest_timestamp": None,
            "sip_latest_timestamp": None,

            "feed_error": str(error),
            "error": str(error),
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
