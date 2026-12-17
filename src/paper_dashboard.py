
import streamlit as st

from src.paper_monitor import get_paper_monitoring_report
from src.paper_reconciliation import reconcile_paper_orders
from src.paper_account_state import get_paper_account_state


def _show_section(title, value):
    st.subheader(title)

    if value is None:
        st.info("No data available.")
    elif isinstance(value, (dict, list)):
        st.json(value)
    else:
        st.write(value)


def render_paper_dashboard():
    st.header("ECHO PAPER TRADING MONITOR")

    st.caption(
        "Read-only monitoring • Alpaca paper account • "
        "No live orders"
    )

    if st.button(
        "REFRESH PAPER ACCOUNT",
        key="echo_refresh_paper",
    ):
        st.rerun()

    # Account snapshot
    st.subheader("ACCOUNT RISK SNAPSHOT")

    account_state = get_paper_account_state()

    if account_state.get("success") is True:
        col1, col2 = st.columns(2)

        col1.metric(
            "Account Equity",
            f'${account_state["equity"]:,.2f}',
        )

        col2.metric(
            "Buying Power",
            f'${account_state["buying_power"]:,.2f}',
        )

        col1.metric(
            "Daily Reference Equity",
            f'${account_state["daily_start_equity"]:,.2f}',
        )

        col2.metric(
            "Paper Trades Today",
            account_state["trades_today"],
        )

        st.caption(
            "Daily reference uses previous-close equity, "
            "not a saved start-of-day snapshot."
        )

    else:
        st.error(
            "Account snapshot unavailable: "
            + account_state.get("error", "Unknown error")
        )

    st.divider()

    # Broker monitoring
    try:
        report = get_paper_monitoring_report()

        if not isinstance(report, dict):
            st.error("Invalid paper monitoring response.")
            return

        if report.get("success") is False:
            st.error(
                report.get("error", "Paper account check failed.")
            )
            return

        st.success("Paper account monitoring loaded.")

        _show_section(
            "ACCOUNT STATUS",
            report.get("account"),
        )

        _show_section(
            "OPEN POSITIONS",
            report.get("positions", []),
        )

        _show_section(
            "BROKER ORDER HISTORY",
            report.get("orders", []),
        )

    except Exception as exc:
        st.error(f"Paper monitoring error: {exc}")

    st.divider()
    st.subheader("ORDER RECONCILIATION")

    if st.button(
        "CHECK LEDGER AGAINST BROKER",
        key="echo_reconcile_paper",
    ):
        with st.spinner("Comparing paper orders..."):
            result = reconcile_paper_orders()

        if not isinstance(result, dict):
            st.error("Invalid reconciliation response.")
            return

        if result.get("success") is not True:
            st.error(
                result.get("error", "Reconciliation failed.")
            )
            return

        if result.get("reconciled") is True:
            st.success("Broker orders and ledger are matching.")
        else:
            st.warning(
                "Differences found. Review the records below."
            )

        st.metric(
            "Broker Orders Checked",
            result.get("broker_orders_checked", 0),
        )

        st.metric(
            "Ledger Records Checked",
            result.get("ledger_orders_checked", 0),
        )

        _show_section(
            "MISSING FROM ECHO LEDGER",
            result.get("missing_from_ledger", []),
        )

        _show_section(
            "MISSING FROM BROKER",
            result.get("missing_from_broker", []),
        )

        _show_section(
            "STATUS MISMATCHES",
            result.get("status_mismatches", []),
        )
