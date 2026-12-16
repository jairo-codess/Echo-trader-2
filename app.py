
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
    evaluate_trade,
)
from src.database import log_decision
from src.ai_engine import rank_opportunities
from src.portfolio_manager import (
    get_portfolio_summary,
    calculate_exposure_percent,
)


st.set_page_config(
    page_title="ECHO 3.0",
    page_icon="📈",
    layout="wide",
)

st.title("ECHO 3.0")
st.caption("AI-Powered Market Intelligence, Portfolio Analysis & Risk System")

st.warning(
    "PAPER ACCOUNT ONLY — Order execution is disabled. "
    "No trades will be submitted."
)


def display_value(value, fallback="Unavailable"):
    if value is None or value == "":
        return fallback
    return str(value)


def safe_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


# --------------------------------------------------
# SYSTEM STATUS
# --------------------------------------------------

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


# --------------------------------------------------
# MARKET STATUS
# --------------------------------------------------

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
    "Market clock checked: "
    + display_value(market.get("timestamp"))
)

if session != "REGULAR":
    st.warning(
        "Regular market hours are inactive. "
        "New trade approvals are blocked."
    )

st.divider()


# --------------------------------------------------
# ACCOUNT OVERVIEW
# --------------------------------------------------

st.subheader("Account Overview")

account_data = None
equity = 0.0
buying_power = 0.0
positions = []
risk_status = None
account_error = None

try:
    account_data = get_account_overview()

    equity = safe_float(account_data.get("equity"))
    buying_power = safe_float(account_data.get("buying_power"))
    positions = account_data.get("positions", [])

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
    c4.metric("Account Status", account_data.get("status", "Unknown"))
else:
    c1.metric("Account Equity", "Unavailable")
    c2.metric("Buying Power", "Unavailable")
    c3.metric("Open Positions", "Unavailable")
    c4.metric("Account Status", "Unavailable")

if account_error:
    st.error("New risk approvals are disabled.")

st.divider()


# --------------------------------------------------
# PORTFOLIO INTELLIGENCE
# --------------------------------------------------

st.subheader("Portfolio Intelligence")

portfolio = get_portfolio_summary(positions)

exposure_percent = calculate_exposure_percent(
    portfolio["total_exposure"],
    equity,
)

p1, p2, p3, p4 = st.columns(4)

p1.metric(
    "Total Position Exposure",
    f"${portfolio['total_exposure']:,.2f}",
)

p2.metric(
    "Exposure vs Equity",
    f"{exposure_percent:.2f}%"
    if exposure_percent is not None else "Unavailable",
)

p3.metric(
    "Unrealized P&L",
    f"${portfolio['total_unrealized_pnl']:,.2f}",
)

p4.metric(
    "Position Count",
    portfolio["position_count"],
)

st.caption(
    "Portfolio values are broker-reported snapshots. "
    "Unrealized P&L is not realized profit."
)

if portfolio["unknown_market_values"]:
    st.warning(
        f"{portfolio['unknown_market_values']} position(s) have "
        "unavailable market values. Exposure visibility is incomplete."
    )

if portfolio["positions"]:
    st.markdown("#### Open Position Breakdown")

    st.dataframe(
        [
            {
                "Symbol": item["symbol"],
                "Side": item["side"],
                "Quantity": item["quantity"],
                "Market Value": (
                    f"${item['market_value']:,.2f}"
                    if item["market_value"] is not None
                    else "Unavailable"
                ),
                "Average Entry": f"${item['average_entry']:,.2f}",
                "Current Price": f"${item['current_price']:,.2f}",
                "Unrealized P&L": f"${item['unrealized_pnl']:,.2f}",
                "P&L %": f"{item['unrealized_pnl_percent']:.2f}%",
            }
            for item in portfolio["positions"]
        ],
        use_container_width=True,
        hide_index=True,
    )
else:
    st.info("No open positions reported by Alpaca.")

st.caption(
    "ECHO currently reports broker positions but does not yet "
    "manage protective stops for existing positions. "
    "Combined stop-loss risk is not yet verified."
)

st.divider()


# --------------------------------------------------
# ACCOUNT RISK PROTECTION
# --------------------------------------------------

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

    if risk_status.get("approved"):
        st.success("Current account risk checks passed.")
    else:
        st.error(
            "RISK LOCKOUT: "
            + risk_status.get("reason", "Risk check failed.")
        )

    if risk_status.get("daily_start_equity"):
        st.caption(
            f"Daily baseline: "
            f"${risk_status['daily_start_equity']:,.2f}"
        )

    if risk_status.get("high_water_mark"):
        st.caption(
            f"Recorded high-water mark: "
            f"${risk_status['high_water_mark']:,.2f}"
        )

st.caption(
    "Risk baselines use persisted account snapshots. "
    "They are not continuous intraday monitoring."
)

st.divider()


# --------------------------------------------------
# MARKET INTELLIGENCE
# --------------------------------------------------

st.subheader("ECHO Market Intelligence")

st.caption(
    "One-minute candles | EMA 9/21 | RSI | MACD | "
    "Volume confirmation | IEX live-data qualification"
)

st.caption(
    "Indicator agreement and opportunity scores are not "
    "probabilities of profit."
)

if st.button("RUN / REFRESH MARKET SCAN", type="primary"):
    if session != "REGULAR":
        st.warning(
            "The scan can be reviewed outside regular hours, "
            "but trade qualification requires regular hours."
        )

    if session == "UNKNOWN":
        st.error("Market status unavailable. Scan blocked.")

    else:
        with st.spinner("Scanning watchlist and ranking opportunities..."):
            try:
                raw_results = scan_watchlist(market)

                intelligence = rank_opportunities(
                    raw_results,
                    market,
                )

                st.session_state["scan_results"] = (
                    intelligence["all_results"]
                )

                st.session_state["intelligence"] = intelligence

                st.session_state["scan_timestamp"] = (
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                )

                for item in intelligence["all_results"]:
                    log_decision(
                        symbol=item.get("symbol", "UNKNOWN"),
                        decision=item.get("decision", "UNAVAILABLE"),
                        confidence=item.get("confidence", 0),
                        explanation=item.get("message", ""),
                    )

            except Exception as error:
                st.error(f"Market scan failed: {error}")

results = st.session_state.get("scan_results", [])
intelligence = st.session_state.get("intelligence", {})


# --------------------------------------------------
# AI OPPORTUNITY RANKING
# --------------------------------------------------

if intelligence:
    st.subheader("AI Opportunity Ranking")

    regime = intelligence.get("regime", {})

    regime_name = regime.get("regime", "UNCONFIRMED")

    st.metric("Watchlist Regime", regime_name)
    st.write(regime.get("description", "Regime unavailable."))

    b1, b2, b3 = st.columns(3)

    b1.metric(
        "Bullish Symbols",
        regime.get("bullish_symbols", 0),
    )

    b2.metric(
        "Bearish Symbols",
        regime.get("bearish_symbols", 0),
    )

    b3.metric(
        "Eligible Data Sources",
        regime.get("eligible_symbols", 0),
    )

    st.caption(
        "Regime represents the direction of eligible stocks "
        "in this watchlist. It is not a broad-market index reading."
    )

    opportunities = intelligence.get(
        "ranked_opportunities",
        [],
    )

    st.metric(
        "Qualified Directional Setups",
        intelligence.get("qualified_count", 0),
    )

    if opportunities:
        st.markdown("#### Strongest Setups")

        for item in opportunities:
            rank = item.get("opportunity_rank", "-")
            symbol = item.get("symbol", "UNKNOWN")
            decision = item.get("decision", "NO TRADE")
            score = item.get("opportunity_score", 0)

            with st.expander(
                f"#{rank} {symbol} — {decision} | "
                f"Opportunity Score: {score}/100",
                expanded=(rank == 1),
            ):
                st.write(
                    item.get(
                        "opportunity_reason",
                        "No explanation available.",
                    )
                )

                st.write(
                    f"Price: ${safe_float(item.get('price')):,.2f}"
                )

                st.write(
                    f"RSI: {safe_float(item.get('rsi')):.2f} | "
                    f"Relative Volume: "
                    f"{safe_float(item.get('volume_ratio')):.2f}x"
                )

                if decision == "SHORT":
                    st.warning(
                        "SHORT SETUP — Ranking only. "
                        "Current risk controls block short selling."
                    )

    else:
        st.info(
            "No qualified opportunities. ECHO will not force a trade."
        )

    st.divider()


# --------------------------------------------------
# FULL MARKET SCANNER
# --------------------------------------------------

if results:
    st.subheader("Full Market Scanner")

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
            expanded=False,
        ):
            if data_status == "LIVE" and feed_used == "IEX":
                st.success("LIVE IEX DATA")
            elif data_status in ("DELAYED", "LAST SESSION"):
                st.warning("DELAYED / LAST SESSION DATA — No approval")
            elif data_status == "STALE":
                st.error("STALE DATA — No approval")
            else:
                st.info(f"Data status: {data_status}")

            st.markdown("#### Data Diagnostics")

            d1, d2 = st.columns(2)

            d1.metric("Data Feed", feed_used)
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
                    st.write(
                        f"{label}: {error or 'No reported error'}"
                    )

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
                f"${safe_float(result.get('price')):,.2f}",
            )

            b.metric(
                "RSI",
                f"{safe_float(result.get('rsi')):.2f}",
            )

            c.metric(
                "Volume vs Average",
                f"{safe_float(result.get('volume_ratio')):.2f}x",
            )

            st.write(
                f"EMA 9: ${safe_float(result.get('ema_9')):.2f} | "
                f"EMA 21: ${safe_float(result.get('ema_21')):.2f}"
            )

            st.write(
                f"MACD: {safe_float(result.get('macd')):.4f} | "
                f"MACD Signal: "
                f"{safe_float(result.get('macd_signal')):.4f}"
            )

            st.write(
                f"Bullish votes: {result.get('bullish_votes', 0)}/3 | "
                f"Bearish votes: {result.get('bearish_votes', 0)}/3"
            )

            st.caption(
                "Indicator agreement is not a probability of profit."
            )

            st.markdown("#### Independent Risk Decision")

            valid_data = (
                session == "REGULAR"
                and data_status == "LIVE"
                and feed_used == "IEX"
                and result.get("volume_confirmed", False)
                and decision in ("LONG", "SHORT")
            )

            if not account_data or not risk_status:
                st.error(
                    "BLOCKED — Account or risk data unavailable."
                )
                continue

            if not risk_status.get("approved"):
                st.error(
                    "BLOCKED — "
                    + risk_status.get("reason", "Risk lockout.")
                )
                continue

            if decision == "SHORT":
                st.warning(
                    "BLOCKED — Short selling remains disabled "
                    "pending borrow and margin verification."
                )
                continue

            if decision != "LONG":
                st.info(
                    "NO TRADE — Scanner did not identify an eligible "
                    "long setup."
                )
                continue

            if not valid_data:
                st.warning(
                    "BLOCKED — Data, session, feed, or volume "
                    "requirements were not met."
                )
                continue

            approval = evaluate_trade(
                equity=equity,
                buying_power=buying_power,
                entry_price=safe_float(result.get("price")),
                side=decision,
                positions=positions,
                symbol=symbol,
                data_is_valid=valid_data,
                market_is_open=(session == "REGULAR"),
            )

            if approval.get("approved"):
                st.success(
                    "RISK CHECK PASSED — PAPER PREVIEW ONLY"
                )

                st.write(
                    f"Estimated quantity: {approval['quantity']} shares"
                )

                st.write(
                    f"Position value: "
                    f"${approval['position_value']:,.2f}"
                )

                st.write(
                    f"Estimated risk at stop: "
                    f"${approval['risk_amount']:,.2f}"
                )

                st.write(
                    f"Illustrative stop: "
                    f"${approval['stop_price']:.2f}"
                )

                st.write(
                    f"Illustrative take profit: "
                    f"${approval['take_profit_price']:.2f}"
                )

            else:
                st.error(
                    "BLOCKED — "
                    + approval.get("reason", "Risk check failed.")
                )

            st.caption(
                "Approval is a calculation only. No order is submitted."
            )

else:
    st.info("Run a market scan to generate the first analysis.")

st.divider()


# --------------------------------------------------
# EXECUTION SAFETY
# --------------------------------------------------

st.subheader("Execution Safety")

st.success(
    "Trading mode: PAPER"
    if PAPER_MODE
    else "Trading mode: BLOCKED"
)

st.write("Market analysis: Enabled")
st.write("Opportunity ranking: Enabled")
st.write("Portfolio analysis: Enabled")
st.write("Independent risk checks: Enabled")
st.write("Short-sale approval: Blocked")
st.write("Order execution: DISABLED")
st.write("Live trading: LOCKED")

st.divider()

st.caption(
    "ECHO 3.0 | Dashboard refreshed: "
    + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
)
