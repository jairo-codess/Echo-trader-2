
from src.paper_sizing import calculate_paper_quantity
from src.paper_trade_limits import evaluate_paper_trade_limits


def run_paper_preflight(
    equity,
    buying_power,
    entry_price,
    daily_start_equity,
    current_equity,
    trades_today,
    stop_percent=0.01,
):
    sizing = calculate_paper_quantity(
        equity=equity,
        buying_power=buying_power,
        entry_price=entry_price,
        stop_percent=stop_percent,
    )

    if sizing.get("approved") is not True:
        return {
            "approved": False,
            "reason": sizing.get(
                "reason", "Position sizing rejected."
            ),
            "paper_only": True,
        }

    limits = evaluate_paper_trade_limits(
        daily_start_equity=daily_start_equity,
        current_equity=current_equity,
        trades_today=trades_today,
    )

    if limits.get("approved") is not True:
        return {
            "approved": False,
            "reason": limits.get(
                "reason", "Daily limits rejected."
            ),
            "sizing": sizing,
            "limits": limits,
            "paper_only": True,
        }

    return {
        "approved": True,
        "quantity": sizing["quantity"],
        "position_value": sizing["position_value"],
        "estimated_risk": sizing["estimated_risk"],
        "risk_budget": sizing["risk_budget"],
        "limits": limits,
        "sizing": sizing,
        "paper_only": True,
        "order_submitted": False,
    }
