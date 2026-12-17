
import streamlit as st

from src.paper_monitor import get_paper_monitoring_report
from src.paper_reconciliation import reconcile_paper_orders
from src.paper_account_state import get_paper_account_state
from src.paper_bracket_verifier import verify_paper_bracket
from src.paper_fill_manager import inspect_filled_paper_order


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
            "Daily reference is saved on the first account-state "
            "check for the calendar day. It is not guaranteed to "
            "represent market-open equity."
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

        _show_section("ACCOUNT STATUS", report.get("account"))
        _show_section("OPEN POSITIONS", report.get("positions", []))
        _show_section("BROKER ORDER HISTORY", report.get("orders", []))

    except Exception as exc:
        st.error(f"Paper monitoring error: {exc}")

    st.divider()

    # Existing bracket verification
    st.subheader("BRACKET PROTECTION CHECK")

    st.caption(
        "Read-only broker verification of attached stop-loss "
        "and take-profit legs."
    )

    order_id = st.text_input(
        "Alpaca paper order ID",
        key="echo_bracket_order_id",
        placeholder="Paste broker order ID",
    ).strip()

    if st.button(
        "VERIFY BRACKET PROTECTION",
        key="echo_verify_bracket",
    ):
        if not order_id:
            st.warning("Enter an order ID first.")
        else:
            with st.spinner("Checking broker order and exit legs..."):
                result = verify_paper_bracket(order_id)

            if not isinstance(result, dict):
                st.error("Invalid bracket verification response.")
            elif result.get("verified") is True:
                st.success("Both protective bracket legs were found.")

                st.metric(
                    "Broker Order Status",
                    result.get("order_status", "Unknown"),
                )
                st.metric(
                    "Filled Quantity",
                    result.get("filled_quantity") or "Not filled",
                )
                st.metric(
                    "Average Fill Price",
                    result.get("filled_average_price") or "Unavailable",
                )

                st.write("Stop-loss leg:", result.get("stop_found"))
                st.write("Take-profit leg:", result.get("target_found"))
            else:
                st.error(
                    result.get(
                        "reason",
                        "Bracket protection could not be verified.",
                    )
                )

                if result.get("legs_found") is not None:
                    st.write("Protective legs found:", result["legs_found"])

    st.divider()

    # Actual fill-price inspection
    st.subheader("ACTUAL FILL-PRICE PROTECTION")

    st.caption(
        "Compares the broker-reported fill price with the "
        "existing protective exit prices. Read-only; does not "
        "modify orders."
    )

    fill_order_id = st.text_input(
        "Paper order ID for fill inspection",
        key="echo_fill_order_id",
        placeholder="Paste a filled paper order ID",
    ).strip()

    if st.button(
        "INSPECT ACTUAL FILL",
        key="echo_inspect_fill",
    ):
        if not fill_order_id:
            st.warning("Enter an order ID first.")
        else:
            with st.spinner("Inspecting broker fill and protection..."):
                result = inspect_filled_paper_order(fill_order_id)

            if not isinstance(result, dict):
                st.error("Invalid fill inspection response.")
            else:
                status = result.get("status", "UNKNOWN")

                if status == "PROTECTION_VERIFIED":
                    st.success("Fill-price protection matches.")
                elif status == "NOT_FILLED":
                    st.warning("The broker order is not fully filled.")
                else:
                    st.error(
                        result.get(
                            "reason",
                            "Protection needs review.",
                        )
                    )

                st.write("Inspection status:", status)
                st.write(
                    "Average fill price:",
                    result.get("average_fill_price", "Unavailable"),
                )
                st.write(
                    "Filled quantity:",
                    result.get("filled_quantity", "Unavailable"),
                )
                st.write(
                    "Expected stop:",
                    result.get("expected_stop_price", "Unavailable"),
                )
                st.write(
                    "Broker stop:",
                    result.get("broker_stop_price", "Unavailable"),
                )
                st.write(
                    "Expected target:",
                    result.get("expected_target_price", "Unavailable"),
                )
                st.write(
                    "Broker target:",
                    result.get("broker_target_price", "Unavailable"),
                )

                st.write(
                    "Stop matches:",
                    result.get("stop_matches", False),
                )
                st.write(
                    "Target matches:",
                    result.get("target_matches", False),
                )

    st.divider()

    # Order reconciliation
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
