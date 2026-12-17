
import streamlit as st
from datetime import datetime
import math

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

from src.protective_order_check import get_protective_stop_report
from src.final_approval import evaluate_final_approval
from src.safety_report import build_safety_report
from src.safety_dashboard import render_safety_dashboard
from src.safety_logger import record_safety_event
from src.safety_history import get_safety_history_summary
from src.paper_dashboard import render_paper_dashboard
from src.paper_system_check import run_paper_system_check
# --------------------------------------------------
# PAGE
# --------------------------------------------------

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

def safe_float(value, default=None):
    if isinstance(value, bool):
        return default

    try:
        number = float(value)

        if not math.isfinite(number):
            return default

        return number

    except (TypeError, ValueError, OverflowError):
        return default


def money(value):
    number = safe_float(value)

    if number is None:
        return "Unavailable"

    return f"${number:,.2f}"


def display_value(value, fallback="Unavailable"):
    if value is None or value == "":
        return fallback

    return str(value)


def is_regular_session(market_status):
    if not isinstance(market_status, dict):
        return False

    return str(
        market_status.get("session", "")
    ).upper() in ("REG", "REGULAR")


def approval_result(value, reason):
    return {
        "approved": value is True,
        "reason": reason,
    }


def get_reason(result, fallback):
    if isinstance(result, dict):
        return str(result.get("reason", fallback))

    return fallback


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
        raise ValueError("Invalid market status response.")

except Exception as error:
    market = {
        "session": "UNKNOWN",
        "message": str(error),
    }

session = market.get("session", "UNKNOWN")
market_open = is_regular_session(market)

st.metric("Current Session", session)

st.write(
    market.get("message", "Market status unavailable.")
)

st.caption(
    "Market clock checked: "
    + display_value(market.get("timestamp"))
)

if not market_open:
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
account_error = None
equity = None
buying_power = None
positions = []
risk_status = None

try:
    account_data = get_account_overview()

    if not isinstance(account_data, dict):
        raise ValueError("Invalid account response.")

    equity = safe_float(account_data.get("equity"))
    buying_power = safe_float(
        account_data.get("buying_power")
    )

    positions = account_data.get("positions", [])

    if not isinstance(positions, (list, tuple)):
        raise ValueError("Invalid positions response.")

    if equity is None or equity <= 0:
        raise ValueError("Account equity is unavailable.")

    if buying_power is None or buying_power < 0:
        raise ValueError("Buying power is unavailable.")

    risk_status = update_account_risk_state(
        equity,
        buying_power,
    )

except Exception as error:
    account_error = str(error)
    st.error(f"Account information unavailable: {error}")

if account_data and equity is not None:
    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Account Equity", money(equity))
    c2.metric("Buying Power", money(buying_power))
    c3.metric("Open Positions", len(positions))
    c4.metric(
        "Account Status",
        account_data.get("status", "Unknown"),
    )

else:
    st.warning(
        "Account data unavailable. New approvals are blocked."
    )


st.divider()


# --------------------------------------------------
# PORTFOLIO INTELLIGENCE
# --------------------------------------------------

st.subheader("Portfolio Intelligence")

portfolio = None
portfolio_risk = None

try:
    if account_data:
        portfolio = get_portfolio_summary(positions)

        portfolio_risk = analyze_portfolio_risk(
            positions=positions,
            equity=equity,
        )

except Exception as error:
    st.error(f"Portfolio analysis failed: {error}")

if portfolio:
    exposure_percent = calculate_exposure_percent(
        portfolio.get("total_exposure", 0),
        equity,
    )

    p1, p2, p3, p4 = st.columns(4)

    p1.metric(
        "Total Position Exposure",
        money(portfolio.get("total_exposure")),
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
        money(portfolio.get("total_unrealized_pnl")),
    )

    p4.metric(
        "Position Count",
        portfolio.get("position_count", 0),
    )

    if portfolio.get("unknown_market_values", 0):
        st.warning(
            "Some position market values are unavailable. "
            "Exposure visibility is incomplete."
        )

    position_rows = []

    for item in portfolio.get("positions", []):
        position_rows.append({
            "Symbol": item.get("symbol"),
            "Side": item.get("side"),
            "Quantity": item.get("quantity"),
            "Market Value": money(item.get("market_value")),
            "Average Entry": money(item.get("average_entry")),
            "Current Price": money(item.get("current_price")),
            "Unrealized P&L": money(item.get("unrealized_pnl")),
        })

    if position_rows:
        st.markdown("#### Open Positions")

        st.dataframe(
            position_rows,
            use_container_width=True,
            hide_index=True,
        )

    else:
        st.info("No open positions reported by Alpaca.")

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

    if portfolio_risk.get("approved") is True:
        st.success("Portfolio risk checks passed.")
    else:
        st.error(
            "Portfolio risk blocked: "
            + portfolio_risk.get(
                "reason",
                "Risk information incomplete.",
            )
        )

    if portfolio_risk.get("unknown_stop_count", 0):
        st.warning(
            "One or more positions have unknown stop risk. "
            "The portfolio risk gate will block approval."
        )

else:
    st.error("Portfolio risk information unavailable.")


st.divider()


# --------------------------------------------------
# ACCOUNT RISK CONTROLS
# --------------------------------------------------

st.subheader("Account Risk Controls")

settings = get_risk_settings()

r1, r2, r3 = st.columns(3)

r1.metric(
    "Maximum Risk Per Trade",
    f"{settings['max_risk_per_trade'] * 100:.2f}%",
)

r2.metric(
    "Maximum Position Size",
    f"{settings['max_position_fraction'] * 100:.0f}%",
)

r3.metric(
    "Maximum Daily Loss",
    f"{settings['max_daily_loss'] * 100:.0f}%",
)

r4, r5, r6 = st.columns(3)

r4.metric(
    "Maximum Drawdown",
    f"{settings['max_drawdown'] * 100:.0f}%",
)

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

    if risk_status.get("approved") is True:
        st.success("Account risk checks passed.")
    else:
        st.error(
            "ACCOUNT RISK LOCKOUT — "
            + get_reason(risk_status, "Risk check failed.")
        )

else:
    st.error("Risk baseline unavailable. Approval is blocked.")

st.caption(
    "Risk baselines use persisted account snapshots. "
    "They are not continuous intraday monitoring."
)


st.divider()


# --------------------------------------------------
# PROTECTIVE STOP REPORT
# --------------------------------------------------

st.subheader("Broker Protective Stop Check")

if "protective_stop_report" not in st.session_state:
    st.session_state["protective_stop_report"] = None

if st.button("Refresh Protective Stop Check"):
    st.session_state["protective_stop_report"] = None

if st.session_state["protective_stop_report"] is None:
    if PAPER_MODE is True:
        try:
            with st.spinner("Checking paper-account open orders..."):
                st.session_state["protective_stop_report"] = (
                    get_protective_stop_report()
                )
        except Exception as error:
            st.session_state["protective_stop_report"] = {
                "approved": False,
                "status": "CHECK FAILED",
                "results": [],
                "error": str(error),
            }
    else:
        st.session_state["protective_stop_report"] = {
            "approved": False,
            "status": "PAPER MODE DISABLED",
            "results": [],
        }

protective_report = st.session_state["protective_stop_report"]

if isinstance(protective_report, dict):
    if protective_report.get("approved") is True:
        st.success(
            "Open-order stop coverage check passed: "
            + protective_report.get("status", "APPROVED")
        )
    else:
        st.error(
            "Protective stop check blocked: "
            + protective_report.get("status", "UNKNOWN")
        )

    for item in protective_report.get("results", []):
        st.write(
            f"{item.get('symbol', 'UNKNOWN')}: "
            f"{item.get('reason', 'No details available.')}"
        )

    if protective_report.get("error"):
        st.caption(protective_report["error"])

st.caption(
    "This is an open-order coverage check, not a guarantee "
    "that a stop will execute. It does not submit or modify orders."
)


st.divider()


# --------------------------------------------------
# MARKET INTELLIGENCE SCANNER
# --------------------------------------------------

st.subheader("ECHO Market Intelligence")

st.caption(
    "EMA 9/21 | RSI | MACD | Volume Confirmation | "
    "Volatility Analysis"
)

st.caption(
    "Opportunity scores are ranking scores, not probabilities of profit."
)

if st.button("RUN / REFRESH MARKET SCAN", type="primary"):
    if session == "UNKNOWN":
        st.error("Market status unavailable. Scan blocked.")
    else:
        with st.spinner("Scanning and ranking opportunities..."):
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
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                )

                for item in intelligence.get("all_results", []):
                    if isinstance(item, dict):
                        try:
                            log_decision(
                                symbol=item.get("symbol", "UNKNOWN"),
                                decision=item.get("decision", "UNAVAILABLE"),
                                confidence=item.get("confidence", 0),
                                explanation=item.get("message", ""),
                            )
                        except Exception:
                            pass

            except Exception as error:
                st.error(f"Market scan failed: {error}")


results = st.session_state.get("scan_results", [])

intelligence = st.session_state.get("intelligence", {})


# --------------------------------------------------
# AI OPPORTUNITY RANKING
# --------------------------------------------------

st.subheader("AI Opportunity Ranking")

if intelligence:
    st.metric(
        "Watchlist Market Regime",
        intelligence.get("regime", "UNKNOWN"),
    )

    confirmation = intelligence.get(
        "market_confirmation",
        {},
    )

    if isinstance(confirmation, dict):
        st.markdown("#### SPY / QQQ Confirmation")

        st.write(
            "Market direction: "
            + str(confirmation.get("direction", "UNKNOWN"))
        )

        st.write(
            confirmation.get(
                "reason",
                "No market confirmation details.",
            )
        )

        for item in confirmation.get("results", []):
            if isinstance(item, dict):
                st.write(
                    f"{item.get('symbol', 'UNKNOWN')}: "
                    f"{item.get('direction', 'UNKNOWN')} — "
                    f"{item.get('reason', '')}"
                )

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
        st.markdown("#### Ranked Opportunities")

        for index, item in enumerate(ranked, start=1):
            symbol = item.get("symbol", "UNKNOWN")
            decision = item.get("decision", "NO TRADE")

            with st.expander(
                f"#{index} {symbol} — {decision} | "
                f"Score: {item.get('score', 0)}/100",
                expanded=(index == 1),
            ):
                st.write(item.get("reason", ""))

                st.write("Price:", money(item.get("price")))

                st.write(
                    f"RSI: {safe_float(item.get('rsi'), 0):.2f} | "
                    f"Relative Volume: "
                    f"{safe_float(item.get('volume_ratio'), 0):.2f}x"
                )

                volatility = item.get("volatility", {})
                volatility_filter = item.get("volatility_filter", {})

                if isinstance(volatility, dict):
                    st.write(
                        "Volatility: "
                        + str(volatility.get("status", "UNKNOWN"))
                    )

                if isinstance(volatility_filter, dict):
                    st.write(
                        "Volatility filter: "
                        + str(
                            volatility_filter.get(
                                "reason",
                                "Unavailable",
                            )
                        )
                    )

                if decision == "SHORT":
                    st.warning(
                        "SHORT setup — ranking only. "
                        "Current risk controls block short selling."
                    )

    else:
        st.info(
            "No qualified opportunities. "
            "ECHO will not force a trade."
        )

    rejected = intelligence.get("rejected", [])

    st.markdown("#### Rejected Opportunities")

    if rejected:
        st.dataframe(
            [
                {
                    "Symbol": item.get("symbol", "UNKNOWN"),
                    "Reason": item.get("reason", "No reason supplied."),
                }
                for item in rejected
                if isinstance(item, dict)
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.success("No rejected opportunities.")

else:
    st.info("Run a market scan to generate the first analysis.")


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
        if not isinstance(result, dict):
            continue

        symbol = result.get("symbol", "UNKNOWN")
        decision = result.get("decision", "UNAVAILABLE")

        with st.expander(
            f"{symbol} — {decision} | "
            f"{result.get('data_status', 'UNKNOWN')}",
        ):
            st.write(
                "Data feed:",
                result.get("feed_used", "UNKNOWN"),
            )

            st.write(
                "Candle age:",
                display_value(result.get("candle_age")),
            )

            st.write(
                "Latest candle:",
                display_value(
                    result.get("latest_timestamp")
                    or result.get("timestamp")
                ),
            )

            st.write("Price:", money(result.get("price")))

            st.write(
                f"EMA 9: {money(result.get('ema_9'))} | "
                f"EMA 21: {money(result.get('ema_21'))}"
            )

            st.write(
                f"RSI: {safe_float(result.get('rsi'), 0):.2f} | "
                f"Volume ratio: "
                f"{safe_float(result.get('volume_ratio'), 0):.2f}x"
            )

            volatility = result.get("volatility", {})

            if isinstance(volatility, dict):
                st.write(
                    "Volatility status:",
                    volatility.get("status", "UNKNOWN"),
                )
                st.caption(
                    volatility.get("reason", "")
                )


st.divider()


# --------------------------------------------------
# CENTRAL FINAL APPROVAL
# --------------------------------------------------

st.subheader("ECHO Central Safety Approval")

st.caption(
    "This combines signal, volatility, market, portfolio, "
    "account, paper-mode, and protective-stop checks."
)

ranked = (
    intelligence.get("ranked", [])
    if isinstance(intelligence, dict)
    else []
)

if ranked:
    candidate_labels = [
        (
            f"{item.get('symbol', 'UNKNOWN')} — "
            f"{item.get('decision', 'UNKNOWN')} — "
            f"{item.get('score', 0)}/100"
        )
        for item in ranked
    ]

    selected_index = st.selectbox(
        "Select an opportunity to evaluate",
        range(len(candidate_labels)),
        format_func=lambda index: candidate_labels[index],
    )

    selected = ranked[selected_index]

    symbol = selected.get("symbol", "UNKNOWN")
    decision = str(selected.get("decision", "")).upper()

    validation = selected.get("validation", {})
    volatility_filter = selected.get("volatility_filter", {})
    market_confirmation = selected.get("market_confirmation", {})

    # Convert the validator's "valid" field into the
    # explicit approval format required by the central gate.
    signal_check = approval_result(
        isinstance(validation, dict)
        and validation.get("valid") is True,
        get_reason(validation, "Signal validation unavailable."),
    )

    volatility_check = approval_result(
        isinstance(volatility_filter, dict)
        and volatility_filter.get("approved") is True,
        get_reason(volatility_filter, "Volatility approval unavailable."),
    )

    market_check = approval_result(
        isinstance(market_confirmation, dict)
        and market_confirmation.get("approved") is True,
        get_reason(
            market_confirmation,
            "SPY/QQQ direction confirmation unavailable.",
        ),
    )

    account_ready = (
        isinstance(risk_status, dict)
        and risk_status.get("approved") is True
    )

    portfolio_ready = (
        isinstance(portfolio_risk, dict)
        and portfolio_risk.get("approved") is True
    )

    valid_data = (
        market_open
        and selected.get("data_status") == "LIVE"
        and selected.get("feed_used") == "IEX"
        and selected.get("volume_confirmed") is True
    )

    # evaluate_trade independently enforces account sizing,
    # buying power, duplicate-symbol, position and exposure limits.
    if (
        account_data
        and equity is not None
        and buying_power is not None
        and decision in ("LONG", "SHORT")
    ):
        trade_preview = evaluate_trade(
            equity=equity,
            buying_power=buying_power,
            entry_price=selected.get("price"),
            side=decision,
            positions=positions,
            symbol=symbol,
            data_is_valid=valid_data,
            market_is_open=market_open,
        )
    else:
        trade_preview = {
            "approved": False,
            "reason": "Account, market, or signal information unavailable.",
        }

    # The account gate also requires the individual trade preview
    # to pass. A ranking score alone cannot approve a trade.
    combined_account_check = approval_result(
        account_ready and trade_preview.get("approved") is True,
        (
            "Account and trade-specific risk checks passed."
            if account_ready and trade_preview.get("approved") is True
            else (
                get_reason(risk_status, "Account risk unavailable.")
                if not account_ready
                else get_reason(
                    trade_preview,
                    "Trade preview did not pass.",
                )
            )
        ),
    )

    final_approval = evaluate_final_approval(
        paper_mode=(PAPER_MODE is True),
        market_status=market,
        signal_validation=signal_check,
        volatility_filter=volatility_check,
        market_confirmation=market_check,
        portfolio_risk=(
            portfolio_risk
            if isinstance(portfolio_risk, dict)
            else {"approved": False}
        ),
        account_risk=combined_account_check,
        protective_stop_report=(
            protective_report
            if isinstance(protective_report, dict)
            else {"approved": False}
        ),
    )

    safety_report = build_safety_report(final_approval)

    st.markdown("#### Selected Opportunity")

    st.write(f"Symbol: {symbol}")
    st.write(f"Decision: {decision}")
    st.write(f"Opportunity score: {selected.get('score', 0)}/100")

    render_safety_dashboard(safety_report)

    if trade_preview.get("approved") is True:
        st.success("Trade sizing preview passed.")

        a, b, c = st.columns(3)

        a.metric(
            "Estimated Quantity",
            trade_preview.get("quantity", 0),
        )

        b.metric(
            "Position Value",
            money(trade_preview.get("position_value")),
        )

        c.metric(
            "Estimated Risk",
            money(trade_preview.get("risk_amount")),
        )

        st.write(
            "Illustrative stop:",
            money(trade_preview.get("stop_price")),
        )

        st.write(
            "Illustrative take profit:",
            money(trade_preview.get("take_profit_price")),
        )

    else:
        st.error(
            "Trade sizing blocked: "
            + get_reason(
                trade_preview,
                "Trade preview failed.",
            )
        )

    st.caption(
        "A final approval is a software safety decision only. "
        "It does not place, modify, or cancel an order."
    )

    if st.button(
        "Record This Safety Decision",
        key="record_selected_safety_decision",
    ):
        try:
            saved = record_safety_event(
                final_approval,
                symbol=symbol,
                decision=decision,
                equity=equity,
            )

            if saved.get("saved"):
                st.success("Safety decision saved to the audit history.")
            else:
                st.warning("Safety decision was not saved.")

        except Exception as error:
            st.error(f"Safety logging failed: {error}")

else:
    st.warning(
        "No ranked opportunities are available. "
        "Run a scan before requesting a candidate approval."
    )


st.divider()


# --------------------------------------------------
# SAFETY HISTORY
# --------------------------------------------------

st.subheader("ECHO Safety Audit History")

try:
    history_summary = get_safety_history_summary(limit=100)

    h1, h2, h3 = st.columns(3)

    h1.metric(
        "Recorded Events",
        history_summary.get("total_events", 0),
    )

    h2.metric(
        "Approved",
        history_summary.get("approved", 0),
    )

    h3.metric(
        "Blocked",
        history_summary.get("blocked", 0),
    )

    history = history_summary.get("history", [])

    if history:
        history_rows = []

        for event in history:
            history_rows.append({
                "Timestamp": event.get("timestamp"),
                "Symbol": event.get("symbol") or "—",
                "Decision": event.get("decision") or "—",
                "Status": event.get("status"),
                "Checks Passed": (
                    f"{event.get('checks_passed', 0)}/"
                    f"{event.get('checks_total', 0)}"
                ),
            })

        st.dataframe(
            history_rows,
            use_container_width=True,
            hide_index=True,
        )

    else:
        st.info(
            "No safety decisions have been recorded yet. "
            "Use the record button above to create the first entry."
        )

except Exception as error:
    st.warning(f"Safety history unavailable: {error}")


st.divider()


# --------------------------------------------------
# EXECUTION SAFETY
# --------------------------------------------------

st.subheader("Execution Safety")

if PAPER_MODE is True:
    st.success("Trading Mode: PAPER")
else:
    st.error(
        "PAPER_MODE is not explicitly enabled. "
        "All approvals are blocked."
    )

st.write("Market Intelligence: Enabled")
st.write("AI Opportunity Ranking: Enabled")
st.write("Signal Validation: Enabled")
st.write("SPY / QQQ Confirmation: Enabled")
st.write("Volatility Filtering: Enabled")
st.write("Portfolio Risk Analytics: Enabled")
st.write("Account Risk Management: Enabled")
st.write("Central Safety Gate: Enabled")
st.write("Safety Audit Logging: Enabled")
st.write("Short-Sale Approval: BLOCKED")
st.write("Order Execution: DISABLED")
st.write("Live Trading: LOCKED")

st.divider()

st.caption(
    "ECHO 3.0 | Dashboard refreshed: "
    + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
)
# ==========================================
# ECHO 4.0 — HISTORICAL BACKTESTING
# ==========================================

import streamlit as st

from src.backtest_runner import run_watchlist_backtest


st.divider()
st.header("ECHO 4.0 — Historical Backtesting")

st.caption(
    "Historical market simulation only. "
    "No live orders are placed."
)

col1, col2 = st.columns(2)

with col1:
    backtest_days = st.selectbox(
        "Historical period",
        [90, 180, 365, 730],
        index=2,
        key="echo_backtest_days",
    )

with col2:
    backtest_timeframe = st.selectbox(
        "Candle timeframe",
        ["1Day", "1Hour", "15Min"],
        index=0,
        key="echo_backtest_timeframe",
    )

if st.button(
    "RUN HISTORICAL BACKTEST",
    type="primary",
    use_container_width=True,
    key="echo_run_backtest",
):
    with st.spinner("ECHO is testing historical market data..."):
        try:
            result = run_watchlist_backtest(
                days=backtest_days,
                timeframe=backtest_timeframe,
            )

            st.session_state["echo_backtest_result"] = result

        except Exception as exc:
            st.error(f"Backtest failed: {exc}")

result = st.session_state.get("echo_backtest_result")

if result:
    st.subheader("Backtest Results")

    st.write(
        f"Status: {result.get('status', 'UNKNOWN')}"
    )

    st.write(
        f"Symbols tested: "
        f"{result.get('symbols_tested', 0)} / "
        f"{result.get('symbols_requested', 0)}"
    )

    aggregate = result.get("aggregate", {})

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total Trades",
        aggregate.get("total_trades", 0),
    )

    c2.metric(
        "Win Rate",
        f"{aggregate.get('win_rate', 0):.1f}%",
    )

    c3.metric(
        "Net Profit Sum",
        f"${aggregate.get('net_profit_sum', 0):,.2f}",
    )

    c4.metric(
        "Profit Factor",
        (
            f"{aggregate['profit_factor']:.2f}"
            if aggregate.get("profit_factor") is not None
            else "N/A"
        ),
    )

    st.write(
        "Average Return:",
        f"{aggregate.get('average_return_percent', 0):.2f}%",
    )

    st.write(
        "Worst Single-Symbol Drawdown:",
        f"{aggregate.get('worst_single_symbol_drawdown', 0):.2f}%",
    )

    st.caption(aggregate.get("note", ""))

    st.divider()
    st.subheader("Individual Stock Results")

    for symbol, data in result.get("results", {}).items():
        with st.expander(symbol):
            if data.get("status") != "SUCCESS":
                st.error(data.get("error", "Backtest unavailable."))
                continue

            metrics = data.get("metrics", {})

            st.write(
                f"Historical bars: {data.get('bar_count', 0)}"
            )

            st.metric(
                "Net Profit",
                f"${metrics.get('net_profit', 0):,.2f}",
            )

            st.write(
                f"Return: {metrics.get('return_percent', 0):.2f}%"
            )

            st.write(
                f"Win Rate: {metrics.get('win_rate', 0):.2f}%"
            )

            st.write(
                f"Max Drawdown: "
                f"{metrics.get('max_drawdown_percent', 0):.2f}%"
            )

            st.write(
                f"Trades: {metrics.get('total_trades', 0)}"
            )

st.caption(
    "ECHO BACKTESTING: SIMULATION ONLY — "
    "Historical performance does not guarantee future results."
)
st.divider()

with st.expander(
    "ECHO PAPER TRADING MONITOR",
    expanded=False,
):
    render_paper_dashboard()
st.divider()
st.header("PAPER SYSTEM READINESS")

if st.button("RUN PAPER SYSTEM CHECK"):
    readiness = run_paper_system_check()

    st.metric(
        "Checks Passed",
        readiness["checks_passed"],
    )

    st.metric(
        "Checks Failed",
        readiness["checks_failed"],
    )

    for check in readiness["checks"]:
        if check["passed"]:
            st.success(
                f'{check["name"]}: {check["details"]}'
            )
        else:
            st.error(
                f'{check["name"]}: {check["details"]}'
            )
