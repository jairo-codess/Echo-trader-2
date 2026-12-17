
from src.paper_controller import prepare_paper_trade


def prepare_scanner_opportunities(
    opportunities,
    approvals,
    market_status,
    equity,
    buying_power,
    daily_start_equity,
    current_equity,
    trades_today,
):
    """
    Connects scanner results to paper-trade preflight.
    Preparation only. No broker orders are submitted.
    """

    if not isinstance(opportunities, list):
        return {
            "success": False,
            "error": "Scanner opportunities must be a list.",
            "prepared": [],
        }

    if not isinstance(approvals, dict):
        return {
            "success": False,
            "error": "Final approvals must be a dictionary.",
            "prepared": [],
        }

    prepared = []
    rejected = []

    for opportunity in opportunities:
        if not isinstance(opportunity, dict):
            rejected.append({
                "reason": "Invalid scanner opportunity."
            })
            continue

        signal = opportunity.get("result", opportunity)

        if not isinstance(signal, dict):
            rejected.append({
                "reason": "Invalid scanner signal."
            })
            continue

        symbol = str(
            signal.get("symbol", "")
        ).strip().upper()

        if not symbol:
            rejected.append({
                "reason": "Missing symbol."
            })
            continue

        approval = approvals.get(symbol)

        if not isinstance(approval, dict):
            rejected.append({
                "symbol": symbol,
                "reason": "No final approval found."
            })
            continue

        result = prepare_paper_trade(
            opportunity=opportunity,
            final_approval=approval,
            market_status=market_status,
            equity=equity,
            buying_power=buying_power,
            daily_start_equity=daily_start_equity,
            current_equity=current_equity,
            trades_today=trades_today,
        )

        if result.get("approved") is True:
            prepared.append(result)
        else:
            rejected.append({
                "symbol": symbol,
                "reason": result.get(
                    "reason",
                    "Trade rejected."
                ),
            })

    return {
        "success": True,
        "paper_only": True,
        "orders_submitted": 0,
        "prepared_count": len(prepared),
        "rejected_count": len(rejected),
        "prepared": prepared,
        "rejected": rejected,
    }
