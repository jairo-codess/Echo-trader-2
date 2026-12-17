
import streamlit as st

from src.paper_monitor import get_paper_monitoring_report
from src.paper_reconciliation import reconcile_paper_orders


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

        _show_section(
            "MONITORING DETAILS",
            report,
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
