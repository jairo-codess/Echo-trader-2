
import streamlit as st
from datetime import datetime

from src.system_check import run_system_check

st.set_page_config(
    page_title="ECHO 2.0",
    page_icon="📈",
    layout="wide"
)

st.title("ECHO 2.0")
st.caption("AI-Powered Automated Stock Trading System")

st.warning("PAPER TRADING ONLY — Live trading is locked.")

# System checks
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

# Account overview
st.subheader("Account Overview")

col1, col2, col3, col4 = st.columns(4)

account = None

try:
    from src.alpaca_client import get_account
    account = get_account()
except Exception:
    pass

if account:
    col1.metric(
        "Account Equity",
        f"${float(account.equity):,.2f}"
    )
    col2.metric(
        "Buying Power",
        f"${float(account.buying_power):,.2f}"
    )
else:
    col1.metric("Account Equity", "Unavailable")
    col2.metric("Buying Power", "Unavailable")

col3.metric("Open Positions", "Not connected")
col4.metric("AI Confidence", "Not connected")

st.divider()

# AI analyst
st.subheader("ECHO AI Analyst")

st.info(
    "ECHO is preparing its market analysis engine. "
    "No trading decisions are being generated yet."
)

st.write("**Current decision:** NO TRADE")
st.write("**Market direction:** Awaiting market data")
st.write("**Confidence score:** Not available")

st.divider()

# Watchlist
st.subheader("Starting Watchlist")

watchlist = ["NVDA", "TSLA", "AMD", "MU", "ORCL", "INTC"]

st.write(" | ".join(watchlist))

st.divider()

# Risk manager
st.subheader("Risk Management")

st.write("Risk manager: Foundation installed")
st.write("Position sizing: Not active")
st.write("Daily loss limit: Not configured")
st.write("Live trading: LOCKED")

st.divider()

st.caption(
    f"ECHO 2.0 | Dashboard refreshed: "
    f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
)
