
# src/safety_dashboard.py
# Commit: Add ECHO safety dashboard panel

import streamlit as st


def render_safety_dashboard(report):
    st.subheader("ECHO Safety Monitor")

    if not isinstance(report, dict):
        st.error("Safety report unavailable.")
        return

    approved = report.get("approved") is True

    if approved:
        st.success("All reported safety checks passed.")
    else:
        st.error("ECHO BLOCKED — safety checks need attention.")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Status",
        report.get("status", "UNKNOWN"),
    )

    col2.metric(
        "Checks passed",
        report.get("checks_passed", 0),
    )

    col3.metric(
        "Total checks",
        report.get("checks_total", 0),
    )

    st.caption(
        report.get("summary", "No safety summary available.")
    )

    checks = report.get("checks", [])

    if not isinstance(checks, list) or not checks:
        st.warning("No individual safety checks were supplied.")
        return

    st.markdown("#### Individual checks")

    for check in checks:
        if not isinstance(check, dict):
            continue

        name = str(check.get("name", "Unknown check"))
        reason = str(check.get("reason", "No details available."))

        if check.get("passed") is True:
            st.success(f"{name}: PASS")
        else:
            st.error(f"{name}: BLOCKED")

        st.caption(reason)

    reasons = report.get("rejection_reasons", [])

    if isinstance(reasons, list) and reasons:
        st.markdown("#### Rejection reasons")

        for reason in reasons:
            st.warning(str(reason))

    st.info("Order execution is not performed by this dashboard panel.")
