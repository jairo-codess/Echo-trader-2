
import streamlit as st
from datetime import datetime

from src.system_check import run_system_check
from src.alpaca_client import get_account
from src.market_intelligence import scan_watchlist
from src.market_status import get_market_status
from src.risk_manager import (
    calculate_position_size,
    get_risk_settings
)


st.set_page_config(
    page_title="ECHO 2.0",
    page_icon="📈",
    layout="wide"
)

st.title("ECHO 2.0")
st.caption("AI-Powered Automated Stock Trading System")

st.warning("PAPER TRADING ONLY — Live trading is locked.")

# SYSTEM STATUS

st.subheader("System Status")

if st.button("Refresh System Checks"):
    st.rerun()

checks = run_system_check()

for name, status in checks.items():
    if status in ("Ready", "Connected", "Configured", "PAPER MODE"):
        st.success(f"{name}: {status}")
    else:
        st.warning(f"{name}: {status}")

st.divider()

# MARKET STATUS

st.subheader("Market Session")

market = get_market_status()

st.metric("Current Session", market["session"])
st.write(market["message"])
st.caption(f"Market clock checked: {market['timestamp']}")

if market["session"] == "UNKNOWN":
    st.error("Market status is unknown. New analysis is blocked.")

st.divider()

# ACCOUNT OVERVIEW

st.subheader("Account Overview")

col1, col2, col3, col4 = st.columns(4)

account = None

try:
    account = get_account()
except Exception:
    pass

if account:
    equity = float(account.equity)
    buying_power = float(account.buying_power)

    col1.metric("Account Equity", f"${equity:,.2f}")
    col2.metric("Buying Power", f"${buying_power:,.2f}")
else:
    equity = 0
    col1.metric("Account Equity", "Unavailable")
    col2.metric("Buying Power", "Unavailable")

col3.metric("Open Positions", "Not connected")
col4.metric("AI Confidence", "Analysis only")

st.divider()

# MARKET INTELLIGENCE

st.subheader("ECHO Market Intelligence")

st.caption(
    "One-minute candles | EMA 9/21 | RSI | MACD | "
    "Volume strength | Alpaca IEX feed"
)

st.caption(
    "LIVE means a recent IEX candle, not a guarantee "
    "of a complete market-wide quote."
)

if st.button("RUN / REFRESH MARKET SCAN", type="primary"):
    if market["session"] == "UNKNOWN":
        st.error("Market status unavailable. Scan blocked.")
    else:
        with st.spinner("Checking stock data and analyzing indicators..."):
            results = scan_watchlist(market)
            st.session_state["scan_results"] = results
            st.session_state["scan_timestamp"] = datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )

results = st.session_state.get("scan_results", [])

if results:
    st.subheader("Market Scanner")

    scan_time = st.session_state.get("scan_timestamp")

    if scan_time:
        st.caption(f"Last scan: {scan_time}")

    for result in results:
        symbol = result["symbol"]
        decision = result["decision"]
        data_status = result.get("data_status", "UNKNOWN")

        if decision == "UNAVAILABLE":
            with st.expander(f"{symbol} — DATA UNAVAILABLE"):
                st.error(result.get("error", "Unknown data error"))
            continue

        with st.expander(
            f"{symbol} — {decision} | {data_status} | "
            f"{result['confidence']}% indicator agreement",
            expanded=True
        ):
            if data_status == "LIVE":
                st.success("LIVE IEX CANDLE")

            elif data_status == "DELAYED":
                st.warning("DELAYED DATA — No trade signal")

            elif data_status == "STALE":
                st.error("STALE DATA — No trade signal")

            elif data_status == "PRE-MARKET DATA":
                st.info("PRE-MARKET DATA — Analysis only")

            elif data_status == "AFTER-HOURS DATA":
                st.info("AFTER-HOURS DATA — Analysis only")

            elif data_status == "LAST SESSION":
                st.info("LAST SESSION DATA — Not a live quote")

            else:
                st.warning(f"Data status: {data_status}")

            a, b, c = st.columns(3)

            a.metric("Last Price", f"${result['price']:,.2f}")
            b.metric("RSI", f"{result['rsi']:.2f}")
            c.metric("Candle Age", result["candle_age"])

            st.write(
                f"EMA 9: ${result['ema_9']:.2f} | "
                f"EMA 21: ${result['ema_21']:.2f}"
            )

            st.write(f"MACD: {result['macd']:.4f}")

            v1, v2 = st.columns(2)

            v1.metric(
                "Latest Volume",
                f"{result['volume']:,}"
            )

            v2.metric(
                "Volume vs Average",
                f"{result['volume_ratio']:.2f}x"
            )

            st.write(
                "Volume confirmation: "
                + ("Yes" if result["volume_confirmed"] else "No")
            )

            st.caption(f"Last candle: {result['timestamp']}")

            st.caption(
                "Confidence measures indicator agreement, "
                "not probability of profit."
            )

            if market["session"] != "REGULAR":
                st.caption(
                    "Directional trading signals are disabled "
                    "outside the regular session."
                )

else:
    st.info("Run the market scan to generate the first analysis.")

st.divider()

# RISK MANAGEMENT

st.subheader("Risk Management")

settings = get_risk_settings()

r1, r2, r3, r4 = st.columns(4)

r1.metric(
    "Risk Per Trade",
    f"{settings['max_risk_per_trade'] * 100:.2f}%"
)

r2.metric(
    "Max Position",
    f"{settings['max_position_fraction'] * 100:.0f}%"
)

r3.metric(
    "Daily Loss Threshold",
    f"{settings['max_daily_loss'] * 100:.0f}%"
)

r4.metric(
    "Max Drawdown Threshold",
    f"{settings['max_drawdown'] * 100:.0f}%"
)

st.caption(
    "These are configured limits. Daily loss and drawdown "
    "are not yet tracked or enforced against actual account history."
)

if account and results:
    candidates = [
        item for item in results
        if item["decision"] in ("LONG", "SHORT")
        and item.get("data_status") == "LIVE"
    ]

    if candidates:
        st.subheader("Position Sizing Preview")

        for candidate in candidates:
            sizing = calculate_position_size(
                equity=equity,
                entry_price=candidate["price"]
            )

            st.write(
                f"**{candidate['symbol']} — "
                f"{candidate['decision']}**"
            )

            if sizing["approved"]:
                st.write(
                    f"Estimated quantity: {sizing['quantity']} shares"
                )
                st.write(
                    f"Estimated position value: "
                    f"${sizing['position_value']:,.2f}"
                )
                st.write(
                    f"Estimated risk at stop: "
                    f"${sizing['risk_amount']:,.2f}"
                )
                st.write(
                    f"Illustrative stop: ${sizing['stop_price']:.2f}"
                )
                st.write(
                    f"Illustrative take profit: "
                    f"${sizing['take_profit_price']:.2f}"
                )
            else:
                st.warning(sizing["reason"])

            st.caption(
                "Preview only. No order has been submitted. "
                "Short positions require separate borrow and margin checks."
            )

st.divider()

# EXECUTION SAFETY

st.subheader("Execution Safety")

st.success("Trading mode: PAPER")
st.write("Position sizing: Calculation preview only")
st.write("Daily loss enforcement: Not active")
st.write("Drawdown enforcement: Not active")
st.write("Order execution: DISABLED")
st.write("Live trading: LOCKED")

st.divider()

st.caption(
    f"ECHO 2.0 | Dashboard refreshed: "
    f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
)
