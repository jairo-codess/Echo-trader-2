
import streamlit as st
from datetime import datetime

from src.system_check import run_system_check
from src.market_intelligence import scan_watchlist

st.set_page_config(
    page_title="ECHO 2.0",
    page_icon="📈",
    layout="wide"
)

st.title("ECHO 2.0")
st.caption("AI-Powered Automated Stock Trading System")

st.warning("PAPER TRADING ONLY — Live trading is locked.")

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

st.subheader("Account Overview")

col1, col2, col3, col4 = st.columns(4)

account = None

try:
    from src.alpaca_client import get_account
    account = get_account()
except Exception:
    pass

if account:
    col1.metric("Account Equity", f"${float(account.equity):,.2f}")
    col2.metric("Buying Power", f"${float(account.buying_power):,.2f}")
else:
    col1.metric("Account Equity", "Unavailable")
    col2.metric("Buying Power", "Unavailable")

col3.metric("Open Positions", "Not connected")
col4.metric("AI Confidence", "Analysis only")

st.divider()

st.subheader("ECHO Market Intelligence")

st.caption(
    "One-minute candles | EMA 9/21 | RSI | MACD | Volume | IEX feed"
)

if st.button("RUN MARKET SCAN", type="primary"):
    with st.spinner("Analyzing market data..."):
        results = scan_watchlist()
        st.session_state["scan_results"] = results

results = st.session_state.get("scan_results", [])

if results:
    st.subheader("Market Scanner")

    for result in results:
        symbol = result["symbol"]

        if result["decision"] == "UNAVAILABLE":
            st.warning(
                f"{symbol}: Data unavailable — {result.get('error', 'Unknown error')}"
            )
            continue

        with st.expander(
            f"{symbol} — {result['decision']} "
            f"({result['confidence']}% indicator agreement)",
            expanded=True
        ):
            a, b, c = st.columns(3)

            a.metric("Last Price", f"${result['price']:,.2f}")
            b.metric("RSI", f"{result['rsi']:.2f}")
            c.metric("Volume", f"{result['volume']:,}")

            st.write(
                f"EMA 9: ${result['ema_9']:.2f} | "
                f"EMA 21: ${result['ema_21']:.2f}"
            )

            st.write(f"MACD: {result['macd']:.4f}")

            st.write(
                "Volume confirmation: "
                + ("Yes" if result["volume_confirmed"] else "No")
            )

            st.caption(f"Last candle: {result['timestamp']}")

else:
    st.info("Run the market scan to generate the first analysis.")

st.divider()

st.subheader("Risk Management")

st.write("Risk manager: Foundation installed")
st.write("Position sizing: Not active")
st.write("Daily loss limit: Not configured")
st.write("Order execution: DISABLED")
st.write("Live trading: LOCKED")

st.divider()

st.caption(
    f"ECHO 2.0 | Dashboard refreshed: "
    f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
)
