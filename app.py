
import streamlit as st
from datetime import datetime

from src.config import PAPER_MODE
from src.system_check import run_system_check
from src.alpaca_client import get_account_overview
from src.market_intelligence import scan_watchlist
from src.market_status import get_market_status
from src.risk_manager import (
    get_risk_settings,
    update_account_risk_state,
    get_risk_status,
    evaluate_trade,
)
from src.database import log_decision


st.set_page_config(
    page_title="ECHO 2.0",
    page_icon="📈",
    layout="wide",
)

st.title("ECHO 2.0")
st.caption("AI-Powered Stock Market Intelligence & Risk System")

st.warning(
    "PAPER ACCOUNT ONLY — Order execution is disabled. "
    "No trades will be submitted."
)


def display_value(value, fallback="Unavailable"):
    if value is None or value == "":
        return fallback
    return str(value)


# SYSTEM STATUS

st.subheader("System Status")

if st.button("Refresh System Checks"):
    st.rerun()

checks = run_system_check()

for name, status in checks.items():
    if status in (
        "Ready",
        "Connected",
        "Configured",
        "PAPER MODE",
        "Initialized",
        "DISABLED",
        "LOCKED",
    ):
        st.success(f"{name}: {status}")
    else:
        st.warning(f"{name}: {status}")

st.divider()


# MARKET STATUS

st.subheader("Market Session")

try:
    market = get_market_status()
except Exception as error:
    market = {
        "session": "UNKNOWN",
        "message": str(error),
    }

session = market.get("session", "UNKNOWN")

st.metric("Current Session", session)
st.write(market.get("message", "Market status unavailable."))
st.caption(
    f"Market clock checked: "
    f"{display_value(market.get('timestamp'))}"
)

if session != "REGULAR":
    st.warning(
        "The regular market session is not active. "
        "New trade approvals are blocked."
    )

st.divider()


# ACCOUNT OVERVIEW

st.subheader("Account Overview")

account_data = None
equity = 0
buying_power = 0
positions = []
risk_status = None
account_error = None

try:
    account_data = get_account_overview()

    equity = account_data["equity"]
    buying_power = account_data["buying_power"]
    positions = account_data["positions"]

    risk_status = update_account_risk_state(
        equity=equity,
        buying_power=buying_power,
    )

except Exception as error:
    account_error = str(error)
    st.error(f"Account or risk system unavailable: {account_error}")

c1, c2, c3, c4 = st.columns(4)

if account_data:
    c1.metric("Account Equity", f"${equity:,.2f}")
    c2.metric("Buying Power", f"${buying_power:,.2f}")
    c3.metric("Open Positions", len(positions))
    c4.metric("Account Status", account_data["status"])
else:
    c1.metric("Account Equity", "Unavailable")
    c2.metric("Buying Power", "Unavailable")
    c3.metric("Open Positions", "Unavailable")
    c4.metric("Account Status", "Unavailable")

if account_error:
    st.error("Risk approval is disabled because account data is unavailable.")

st.divider()


# RISK STATUS

st.subheader("Account Risk Protection")

settings = get_risk_settings()

r1, r2, r3, r4 = st.columns(4)

r1.metric(
    "Risk Per Trade",
    f"{settings['max_risk_per_trade'] * 100:.2f}%",
)
r2.metric(
    "Max Position",
    f"{settings['max_position_fraction'] * 100:.0f}%",
)
r3.metric(
    "Daily Loss Limit",
    f"{settings['max_daily_loss'] * 100:.0f}%",
)
r4.metric(
    "Maximum Drawdown",
    f"{settings['max_drawdown'] * 100:.0f}%",
)

if risk_status:
    daily_loss = risk_status.get("daily_loss_percent")
    drawdown = risk_status.get("drawdown_percent")

    rc1, rc2 = st.columns(2)

    rc1.metric(
        "Observed Daily Loss",
        f"{daily_loss * 100:.2f}%"
        if daily_loss is not None else "Unavailable",
    )

    rc2.metric(
        "Observed Drawdown",
        f"{drawdown * 100:.2f}%"
        if drawdown is not None else "Unavailable",
    )

    if risk_status["approved"]:
        st.success("Account risk checks passed.")
    else:
        st.error(
            "RISK LOCKOUT: " + risk_status["reason"]
        )

    if risk_status.get("daily_start_equity"):
        st.caption(
            f"Daily starting equity: "
            f"${risk_status['daily_start_equity']:,.2f}"
        )

    if risk_status.get("high_water_mark"):
        st.caption(
            f"Recorded equity high-water mark: "
            f"${risk_status['high_water_mark']:,.2f}"
        )

st.caption(
    "Risk baselines are persisted in SQLite. "
    "The high-water mark is based on observed account snapshots, "
    "not continuous intraday monitoring."
)

st.divider()


# MARKET INTELLIGENCE

st.subheader("ECHO Market Intelligence")

st.caption(
    "One-minute candles | EMA 9/21 | RSI | MACD | "
    "Volume confirmation | Alpaca market data"
)

st.caption(
    "Indicator agreement is not a probability of profit. "
    "Stale, delayed, or non-qualifying data cannot receive approval."
)

if st.button("RUN / REFRESH MARKET SCAN", type="primary"):
    if session == "UNKNOWN":
        st.error("Market status unavailable. Scan blocked.")
    else:
        with st.spinner("Analyzing market data..."):
            try:
                results = scan_watchlist(market)
                st.session_state["scan_results"] = results
                st.session_state["scan_timestamp"] = (
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                )

                for item in results:
                    log_decision(
                        symbol=item.get("symbol", "UNKNOWN"),
                        decision=item.get("decision", "UNAVAILABLE"),
                        confidence=item.get("confidence", 0),
                        explanation=item.get("message", ""),
                    )

            except Exception as error:
                st.error(f"Market scan failed: {error}")

results = st.session_state.get("scan_results", [])

if results:
    st.subheader("Market Scanner")

    st.caption(
        "Last scan: "
        + display_value(st.session_state.get("scan_timestamp"))
    )

    for result in results:
        symbol = result.get("symbol", "UNKNOWN")
        decision = result.get("decision", "UNAVAILABLE")
        data_status = result.get("data_status", "UNKNOWN")
        feed_used = result.get("feed_used", "Unknown")
        confidence = result.get("confidence", 0)

        with st.expander(
            f"{symbol} — {decision} | {data_status} | "
            f"{confidence}% indicator agreement",
            expanded=True,
        ):
            if data_status == "LIVE":
                st.success("LIVE DATA")
            elif data_status == "DELAYED":
                st.warning("DELAYED DATA — No approval")
            elif data_status == "STALE":
                st.error("STALE DATA — No approval")
            else:
                st.info(f"Data status: {data_status}")

            st.markdown("#### Data Diagnostics")

            d1, d2 = st.columns(2)
            d1.metric("Data Feed Used", feed_used)
            d2.metric(
                "Candle Age",
                display_value(result.get("candle_age")),
            )

            st.caption(
                "Latest selected candle: "
                + display_value(
                    result.get("latest_timestamp")
                    or result.get("timestamp")
                )
            )

            if result.get("iex_latest_timestamp"):
                st.caption(
                    "Latest IEX candle: "
                    + str(result["iex_latest_timestamp"])
                )

            if result.get("sip_latest_timestamp"):
                st.caption(
                    "Latest SIP candle: "
                    + str(result["sip_latest_timestamp"])
                )

            with st.expander("Feed Request Details"):
                for label, key in (
                    ("IEX request", "iex_error"),
                    ("SIP request", "sip_error"),
                    ("General feed information", "feed_error"),
                ):
                    error = result.get(key)
                    st.write(f"{label}: {error or 'No reported error'}")

            if decision == "UNAVAILABLE":
                st.error(
                    result.get("error")
                    or result.get("message")
                    or "Market data unavailable."
                )
                continue

            st.divider()

            a, b, c = st.columns(3)

            a.metric(
                "Last Price",
                f"${result.get('price', 0):,.2f}",
            )
            b.metric("RSI", f"{result.get('rsi', 0):.2f}")
            c.metric(
                "Volume vs Average",
                f"{result.get('volume_ratio', 0):.2f}x",
            )

            st.write(
                f"EMA 9: ${result.get('ema_9', 0):.2f} | "
                f"EMA 21: ${result.get('ema_21', 0):.2f}"
            )

            st.write(
                f"MACD: {result.get('macd', 0):.4f} | "
                f"MACD Signal: {result.get('macd_signal', 0):.4f}"
            )

            st.write(
                f"Bullish votes: {result.get('bullish_votes', 0)}/3 | "
                f"Bearish votes: {result.get('bearish_votes', 0)}/3"
            )

            st.caption(
                "Confidence is indicator agreement, not probability of profit."
            )

            # INDEPENDENT RISK APPROVAL

            st.markdown("#### Independent Risk Decision")

            valid_data = (
                data_status == "LIVE"
                and feed_used == "IEX"
                and result.get("volume_confirmed", False)
                and decision in ("LONG", "SHORT")
            )

            if (
                not account_data
                or not risk_status
                or not risk_status.get("approved")
            ):
                st.error("BLOCKED — Account risk checks unavailable or failed.")
                continue

            if decision not in ("LONG", "SHORT"):
                st.info("NO TRADE — Scanner did not identify a directional setup.")
                continue

            if not valid_data:
                st.warning(
                    "BLOCKED — Data, feed, or volume requirements were not met."
                )
                continue

            approval = evaluate_trade(
                equity=equity,
                buying_power=buying_power,
                entry_price=float(result.get("price", 0)),
                side=decision,
                positions=positions,
                symbol=symbol,
                data_is_valid=valid_data,
                market_is_open=(session == "REGULAR"),
            )

            if approval["approved"]:
                st.success("RISK CHECK PASSED — PAPER PREVIEW ONLY")

                st.write(f"Estimated quantity: {approval['quantity']} shares")
                st.write(
                    f"Position value: ${approval['position_value']:,.2f}"
                )
                st.write(
                    f"Estimated risk at stop: ${approval['risk_amount']:,.2f}"
                )
                st.write(
                    f"Illustrative stop: ${approval['stop_price']:.2f}"
                )
                st.write(
                    f"Illustrative take profit: "
                    f"${approval['take_profit_price']:.2f}"
                )
            else:
                st.error("BLOCKED — " + approval["reason"])

            st.caption(
                "Approval is a calculation only. No order is submitted. "
                "Short trades remain blocked pending borrow and margin checks."
            )

else:
    st.info("Run the market scan to generate the first analysis.")

st.divider()


# EXECUTION SAFETY

st.subheader("Execution Safety")

st.success("Trading mode: PAPER")
st.write("Market analysis: Enabled")
st.write("Independent risk checks: Enabled")
st.write("Persistent account history: Enabled")
st.write("Short-sale approval: Blocked pending verification")
st.write("Order execution: DISABLED")
st.write("Live trading: LOCKED")

st.divider()

st.caption(
    "ECHO 2.0 | Dashboard refreshed: "
    + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
)
