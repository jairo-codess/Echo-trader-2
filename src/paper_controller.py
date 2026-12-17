
from src.paper_executor import submit_paper_order


def prepare_paper_trade(
    opportunity,
    final_approval,
    market_status,
    account_risk,
):
    if not isinstance(opportunity, dict):
        return {"approved": False, "reason": "Invalid opportunity."}

    if not isinstance(final_approval, dict):
        return {"approved": False, "reason": "Missing final approval."}

    if final_approval.get("approved") is not True:
        return {"approved": False, "reason": "Safety gate rejected trade."}

    if not isinstance(account_risk, dict):
        return {"approved": False, "reason": "Missing account risk data."}

    if account_risk.get("approved") is not True:
        return {"approved": False, "reason": "Account risk rejected trade."}

    if not isinstance(market_status, dict):
        return {"approved": False, "reason": "Missing market status."}

    if market_status.get("session") not in ("REG", "REGULAR"):
        return {"approved": False, "reason": "Regular session not confirmed."}

    signal = opportunity.get("result", opportunity)

    if not isinstance(signal, dict):
        return {"approved": False, "reason": "Invalid signal data."}

    decision = str(signal.get("decision", "")).upper()

    if decision != "LONG":
        return {"approved": False, "reason": "Only LONG paper trades supported."}

    symbol = str(signal.get("symbol", "")).upper()
    quantity = opportunity.get("quantity")

    if not symbol or quantity is None:
        return {"approved": False, "reason": "Missing symbol or position size."}

    return {
        "approved": True,
        "symbol": symbol,
        "quantity": quantity,
        "approval": final_approval,
        "market_is_open": True,
        "paper_only": True,
    }


def execute_prepared_paper_trade(prepared):
    if not isinstance(prepared, dict) or prepared.get("approved") is not True:
        return {
            "success": False,
            "error": "Trade was not approved for execution.",
            "paper_only": True,
        }

    return submit_paper_order(
        symbol=prepared["symbol"],
        quantity=prepared["quantity"],
        approval=prepared["approval"],
        market_is_open=prepared["market_is_open"],
    )
