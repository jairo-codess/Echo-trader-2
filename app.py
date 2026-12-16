
import streamlit as st
from datetime import datetime

st.set_page_config(
    page_title="ECHO 2.0",
    page_icon="📈",
    layout="wide"
)

st.title("ECHO 2.0")
st.caption("AI-Powered Automated Stock Trading System")

st.warning("PAPER TRADING MODE — Live trading is disabled.")

# Account overview
st.subheader("Account Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric("Account Equity", "$0.00")
col2.metric("Daily P&L", "$0.00")
col3.metric("Open Positions", "0")
col4.metric("AI Confidence", "Waiting")

st.divider()

# AI analyst
st.subheader("ECHO AI Analyst")

st.info(
    "ECHO is waiting for market data. "
    "The AI decision engine will be connected in a later build."
)

col1, col2 = st.columns(2)

with col1:
    st.markdown("### Market Decision")
    st.write("**Current decision:** NO TRADE")
    st.write("**Confidence:** Not available")
    st.write("**Market direction:** Awaiting analysis")

with col2:
    st.markdown("### Risk Management")
    st.write("**Risk manager:** Not connected")
    st.write("**Daily loss limit:** Not configured")
    st.write("**Position sizing:** Not configured")

st.divider()

# Watchlist
st.subheader("Stock Watchlist")

watchlist = ["NVDA", "TSLA", "AMD", "MU", "ORCL", "INTC"]

for symbol in watchlist:
    st.write(f"**{symbol}** — Awaiting market scanner")

st.divider()

# Bot status
st.subheader("System Status")

st.write("🟢 Dashboard: Online")
st.write("🟡 Alpaca: Not connected")
st.write("🟡 Market Scanner: Pending")
st.write("🟡 AI Engine: Pending")
st.write("🔒 Live Trading: Disabled")

st.divider()

st.caption(
    f"ECHO 2.0 | Last dashboard refresh: "
    f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
)
