
# Commit message: Integrate AI ranking and portfolio risk into dashboard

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

from src.risk_analytics import analyze_portfolio_risk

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

st.caption(
    "AI-Powered Market Intelligence, Portfolio Analysis & Risk System"
)

st.warning(
    "PAPER ACCOUNT ONLY — Order execution is disabled. "
    "No trades will be submitted."
)


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def display_value(value, fallback="Unavailable"):
    if value is None or value == "":
        return fallback

    return str(value)


def safe_float(value, default=0.0):
    if isinstance(value, bool):
        return default

    try:
        result = float(value)

        if result != result or abs(result) == float("inf"):
            return default

        return result

    except (TypeError, ValueError, OverflowError):
        return default


def money(value):
    number = safe_float(value, None)

    if number is None:
        return "Unavailable"

    return f"${number:,.2f}"


def show_status(label, approved, reason):
    if approved:
        st.success(f"{label}: PASSED")
    else:
        st.error(f"{label}: BLOCKED — {reason}")


# --------------------------------------------------
# SYSTEM STATUS
# --------------------------------------------------

st.subheader("System Status")

if st.button("Refresh System Checks"):
    st.rerun()

try:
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

except Exception as error:
    st.error(f"System checks failed: {error}")

st.divider()


# --------------------------------------------------
# MARKET STATUS
# --------------------------------------------------

st.subheader("Market Session")

try:
    market = get_market_status()

    if not isinstance(market, dict):
        raise ValueError("Market status returned invalid data.")

except Exception as error:
    market = {
        "session": "UNKNOWN",
        "message": str(error),
    }

session = market.get("session", "UNKNOWN")

st.metric("Current Session", session)

st.write(
    market.get(
        "message",
        "Market status unavailable.",
    )
)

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
equity = None
buying_power = None
positions = []
risk_status = None
account_error = None

try:
    account_data = get_account_overview()

    if not isinstance(account_data, dict):
        raise ValueError("Account response is invalid.")

    equity = safe_float(
        account_data.get("equity"),
        None,
    )

    buying_power = safe_float(
        account_data.get("buying_power"),
        None,
    )

    positions = account_data.get("positions", [])

    if not isinstance(positions, (list, tuple)):
        raise ValueError("Broker positions response is invalid.")

    if equity is None or equity <= 0:
        raise ValueError("Account equity is unavailable.")

    if buying_power is None or buying_power < 0:
        raise ValueError("Buying power is unavailable.")

    risk_status = update_account_risk_state(
        equity=equity,
        buying_power=buying_power,
    )

except Exception as error:
    account_error = str(error)

    st.error(
        f"Account or risk system unavailable: {account_error}"
    )

c1, c2, c3, c4 = st.columns(4)

if account_data and equity is not None:
    c1.metric("Account Equity", money(equity))
    c2.metric("Buying Power", money(buying_power))
    c3.metric("Open Positions", len(positions))
    c4.metric(
        "Account Status",
        account_data.get("status", "Unknown"),
    )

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

portfolio = None
portfolio_risk = None

try:
    portfolio = get_portfolio_summary(positions)

    portfolio_risk = analyze_portfolio_risk(
        positions=positions,
        equity=equity,
    )

except Exception as error:
    st.error(f"Portfolio analysis failed: {error}")

if portfolio:

    exposure_percent = calculate_exposure_percent(
        portfolio["total_exposure"],
        equity if equity is not None else 0,
    )

    p1, p2, p3, p4 = st.columns(4)

    p1.metric(
        "Total Position Exposure",
        money(portfolio["total_exposure"]),
    )

    p2.metric(
        "Exposure vs Equity",
        (
            f"{exposure_percent:.2f}%"
            if exposure_percent is not None
            else "Unavailable"
        ),
    )

    p3.metric(
        "Unrealized P&L",
        money(portfolio["total_unrealized_pnl"]),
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
            f"{portfolio['unknown_market_values']} position(s) "
            "have unavailable market values. "
            "Exposure visibility is incomplete."
        )

    if portfolio["positions"]:
        st.markdown("#### Open Position Breakdown")

        position_rows = []

        for item in portfolio["positions"]:
            position_rows.append({
                "Symbol": item["symbol"],
                "Side": item["side"],
                "Quantity": item["quantity"],
                "Market Value": money(item["market_value"]),
                "Average Entry": money(item["average_entry"]),
                "Current Price": money(item["current_price"]),
                "Unrealized P&L": money(item["unrealized_pnl"]),
                "P&L %": (
                    f"{item['unrealized_pnl_percent']:.2f}%"
                    if item["unrealized_pnl_percent"] is not None
                    else "Unavailable"
                ),
            })

        st.dataframe(
            position_rows,
            use_container_width=True,
            hide_index=True,
        )

    else:
        st.info("No open positions reported by Alpaca.")

else:
    st.warning("Portfolio information is unavailable.")

if portfolio_risk:

    st.markdown("#### Portfolio Risk Analytics")

    pr1, pr2, pr3 = st.columns(3)

    pr1.metric(
        "Gross Exposure",
        money(portfolio_risk.get("gross_exposure")),
    )

    exposure_ratio = portfolio_risk.get("exposure_ratio")

    pr2.metric(
        "Exposure Ratio",
        (
            f"{exposure_ratio * 100:.2f}%"
            if exposure_ratio is not None
            else "Unavailable"
        ),
    )

    stop_ratio = portfolio_risk.get("stop_risk_ratio")

    pr3.metric(
        "Estimated Stop Risk",
        (
            f"{stop_ratio * 100:.2f}%"
            if stop_ratio is not None
            else "Unavailable"
        ),
    )

    if portfolio_risk.get("approved"):
        st.success("Portfolio risk checks passed.")

    else:
        st.warning(
            "Portfolio risk restriction: "
            + portfolio_risk.get(
                "reason",
                "Portfolio risk checks did not pass.",
            )
        )

    if portfolio_risk.get("unknown_stop_count", 0) > 0:
        st.warning(
            f"{portfolio_risk['unknown_stop_count']} position(s) "
            "have unknown stop risk. Protective orders have not "
            "been verified by this system."
        )

    if portfolio_risk.get("unknown_exposure_count", 0) > 0:
        st.error(
            "One or more position exposures are unknown."
        )

st.caption(
    "Portfolio risk analytics estimates exposure and stop risk. "
    "It does not verify actual broker protective orders."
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

r5, r6 = st.columns(2)

r5.metric(
    "Maximum Open Positions",
    settings["max_open_positions"],
)

r6.metric(
    "Maximum Gross Exposure",
    f"{settings['max_gross_exposure'] * 100:.0f}%",
)

if risk_status:

    daily_loss = risk_status.get("daily_loss_percent")
    drawdown = risk_status.get("drawdown_percent")

    rc1, rc2 = st.columns(2)

    rc1.metric(
        "Observed Daily Loss",
        (
            f"{daily_loss * 100:.2f}%"
            if daily_loss is not None
            else "Unavailable"
        ),
    )

    rc2.metric(
        "Observed Drawdown",
        (
            f"{drawdown * 100:.2f}%"
            if drawdown is not None
            else "Unavailable"
        ),
    )

    if risk_status.get("approved"):
        st.success("Current account risk checks passed.")

    else:
        st.error(
            "RISK LOCKOUT: "
            + risk_status.get(
                "reason",
                "Risk check failed.",
            )
        )

    if risk_status.get("daily_start_equity"):
        st.caption(
            "Daily baseline: "
            + money(risk_status["daily_start_equity"])
        )

    if risk_status.get("high_water_mark"):
        st.caption(
            "Recorded high-water mark: "
            + money(risk_status["high_water_mark"])
        )

else:
    st.error("Risk baseline unavailable. New approvals are blocked.")

st.caption(
    "Risk baselines use persisted account snapshots. "
    "They are not continuous intraday monitoring."
)

st.divider()


# --------------------------------------------------
# MARKET INTELLIGENCE SCANNER
# --------------------------------------------------

st.subheader("ECHO Market Intelligence")

st.caption(
    "One-minute candles | EMA 9/21 | RSI | MACD | "
    "Volume confirmation | Volatility analysis"
)

st.caption(
    "Indicator agreement and opportunity scores are not "
    "probabilities of profit."
)

if st.button(
    "RUN / REFRESH MARKET SCAN",
    type="primary",
):
    if session == "UNKNOWN":
        st.error("Market status unavailable. Scan blocked.")

    else:
        with st.spinner(
            "Scanning watchlist and ranking opportunities..."
        ):

            try:
                raw_results = scan_watchlist(market)

                intelligence = rank_opportunities(
                    raw_results,
                    market,
                )

                st.session_state["scan_results"] = (
                    intelligence.get("all_results", raw_results)
                )

                st.session_state["intelligence"] = intelligence

                st.session_state["scan_timestamp"] = (
                    datetime.now().strftime(
                        "%Y-%m-%d %H:%M:%S"
                    )
                )

                for item in intelligence.get("all_results", []):

                    try:
                        log_decision(
                            symbol=item.get("symbol", "UNKNOWN"),
                            decision=item.get(
                                "decision",
                                "UNAVAILABLE",
                            ),
                            confidence=item.get("confidence", 0),
                            explanation=item.get(
                                "message",
                                "",
                            ),
                        )

                    except Exception as log_error:
                        st.warning(
                            f"Decision logging failed for "
                            f"{item.get('symbol', 'UNKNOWN')}: "
                            f"{log_error}"
                        )

            except Exception as error:
                st.error(f"Market scan failed: {error}")


results = st.session_state.get("scan_results", [])

intelligence = st.session_state.get(
    "intelligence",
    {},
)


# --------------------------------------------------
# AI OPPORTUNITY RANKING
# --------------------------------------------------

if intelligence:

    st.subheader("AI Opportunity Ranking")

    # Current ai_engine.py returns regime as a string.
    regime_name = intelligence.get(
        "regime",
        "UNKNOWN",
    )

    st.metric(
        "Watchlist Market Regime",
        regime_name,
    )

    st.caption(
        "Regime is calculated from eligible watchlist symbols."
    )

    confirmation = intelligence.get(
        "market_confirmation",
        {},
    )

    st.markdown("#### SPY / QQQ Market Confirmation")

    if isinstance(confirmation, dict):

        confirmation_status = confirmation.get(
            "status",
            confirmation.get("regime", "UNKNOWN"),
        )

        st.write(
            f"Market confirmation status: {confirmation_status}"
        )

        if confirmation.get("approved") is False:
            st.warning(
                confirmation.get(
                    "reason",
                    "Market confirmation did not approve a direction.",
                )
            )

        for key in ("spy", "qqq"):
            index_data = confirmation.get(key)

            if isinstance(index_data, dict):
                st.write(
                    f"{key.upper()}: "
                    f"{index_data.get('direction', 'Unavailable')} "
                    f"| {index_data.get('data_status', 'Unknown')}"
                )

    else:
        st.warning("Market confirmation information unavailable.")

    st.divider()

    ranked = intelligence.get("ranked", [])

    st.metric(
        "Qualified Directional Setups",
        intelligence.get("qualified_count", len(ranked)),
    )

    st.write(
        "Ranking status: "
        + intelligence.get("status", "UNKNOWN")
    )

    if ranked:

        st.markdown("#### Strongest Setups")

        for index, item in enumerate(ranked, start=1):

            symbol = item.get("symbol", "UNKNOWN")
            decision = item.get("decision", "NO TRADE")
            score = item.get("score", 0)

            with st.expander(
                f"#{index} {symbol} — {decision} | "
                f"Opportunity Score: {score}/100",
                expanded=(index == 1),
            ):

                st.write(
                    item.get(
                        "reason",
                        "No explanation available.",
                    )
                )

                st.write(
                    f"Price: {money(item.get('price'))}"
                )

                st.write(
                    f"RSI: {safe_float(item.get('rsi')):.2f} | "
                    f"Relative Volume: "
                    f"{safe_float(item.get('volume_ratio')):.2f}x"
                )

                volatility = item.get("volatility", {})

                if isinstance(volatility, dict):
                    st.write(
                        "Volatility: "
                        + str(
                            volatility.get(
                                "status",
                                "Unknown",
                            )
                        )
                    )

                st.write(
                    "Volatility filter: "
                    + str(
                        item.get(
                            "volatility_filter",
                            {},
                        ).get(
                            "reason",
                            "Approved",
                        )
                    )
                )

                if decision == "SHORT":
                    st.warning(
                        "SHORT SETUP — Ranking only. "
                        "Current risk controls block short selling."
                    )

    else:
        st.info(
            "No qualified opportunities. "
            "ECHO will not force a trade."
        )

    rejected = intelligence.get("rejected", [])

    st.markdown("#### Rejected Opportunities")

    st.metric(
        "Rejected Setups",
        len(rejected),
    )

    if rejected:
        st.dataframe(
            [
                {
                    "Symbol": item.get("symbol", "UNKNOWN"),
                    "Reason": item.get(
                        "reason",
                        "No reason supplied.",
                    ),
                }
                for item in rejected
            ],
            use_container_width=True,
            hide_index=True,
        )

    else:
        st.success("No rejected directional setups.")

    st.divider()


# --------------------------------------------------
# FULL MARKET SCANNER
# --------------------------------------------------

if results:

    st.subheader("Full Market Scanner")

    st.caption(
        "Last scan: "
        + display_value(
            st.session_state.get("scan_timestamp")
        )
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
        ):

            if data_status == "LIVE" and feed_used == "IEX":
                st.success("LIVE IEX DATA")

            elif data_status in ("DELAYED", "LAST SESSION"):
                st.warning(
                    "DELAYED / LAST SESSION DATA — No approval"
                )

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
                        f"{label}: "
                        f"{error or 'No reported error'}"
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
                money(result.get("price")),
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
                f"EMA 9: {money(result.get('ema_9'))} | "
                f"EMA 21: {money(result.get('ema_21'))}"
            )

            st.write(
                f"MACD: {safe_float(result.get('macd')):.4f} | "
                f"MACD Signal: "
                f"{safe_float(result.get('macd_signal')):.4f}"
            )

            st.write(
                f"Bullish votes: "
                f"{result.get('bullish_votes', 0)}/3 | "
                f"Bearish votes: "
                f"{result.get('bearish_votes', 0)}/3"
            )

            volatility = result.get("volatility", {})

            if isinstance(volatility, dict):

                st.markdown("#### Volatility Analysis")

                st.write(
                    "Status: "
                    + str(
                        volatility.get(
                            "status",
                            "Unavailable",
                        )
                    )
                )

                if volatility.get("reason"):
                    st.caption(volatility["reason"])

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
                    + risk_status.get(
                        "reason",
                        "Account risk lockout.",
                    )
                )
                continue

            if not portfolio_risk:
                st.error(
                    "BLOCKED — Portfolio risk information unavailable."
                )
                continue

            if not portfolio_risk.get("approved"):
                st.error(
                    "BLOCKED — Portfolio risk restrictions: "
                    + portfolio_risk.get(
                        "reason",
                        "Portfolio risk checks failed.",
                    )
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
                    "NO TRADE — Scanner did not identify an "
                    "eligible LONG setup."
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
                    f"Estimated quantity: "
                    f"{approval['quantity']} shares"
                )

                st.write(
                    f"Position value: "
                    f"{money(approval['position_value'])}"
                )

                st.write(
                    f"Estimated risk at stop: "
                    f"{money(approval['risk_amount'])}"
                )

                st.write(
                    f"Illustrative stop: "
                    f"{money(approval['stop_price'])}"
                )

                st.write(
                    f"Illustrative take profit: "
                    f"{money(approval['take_profit_price'])}"
                )

            else:

                st.error(
                    "BLOCKED — "
                    + approval.get(
                        "reason",
                        "Risk check failed.",
                    )
                )

            st.caption(
                "Approval is a calculation only. "
                "No order is submitted."
            )

else:
    st.info(
        "Run a market scan to generate the first analysis."
    )

st.divider()


# --------------------------------------------------
# EXECUTION SAFETY
# --------------------------------------------------

st.subheader("Execution Safety")

if PAPER_MODE:
    st.success("Trading Mode: PAPER")

else:
    st.error(
        "PAPER_MODE is disabled. Dashboard approvals are blocked."
    )

st.write("Market Intelligence: Enabled")
st.write("AI Opportunity Ranking: Enabled")
st.write("Signal Validation: Enabled")
st.write("SPY / QQQ Confirmation: Enabled")
st.write("Volatility Filtering: Enabled")
st.write("Portfolio Risk Analytics: Enabled")
st.write("Account Risk Management: Enabled")
st.write("Short-Sale Approval: BLOCKED")
st.write("Order Execution: DISABLED")
st.write("Live Trading: LOCKED")

st.divider()

st.caption(
    "ECHO 3.0 | Dashboard refreshed: "
    + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
)
