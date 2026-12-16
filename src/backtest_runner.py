from src.backtest_data import fetch_watchlist_history
from src.backtest_engine import run_backtest

DEFAULT_WATCHLIST = [
    "NVDA",
    "TSLA",
    "AMD",
    "MU",
    "ORCL",
    "INTC",
]


def run_watchlist_backtest(
    symbols=None,
    days=365,
    timeframe="1Day",
    initial_cash=10000,
):
    symbols = symbols or DEFAULT_WATCHLIST

    history = fetch_watchlist_history(
        symbols=symbols,
        days=days,
        timeframe=timeframe,
    )

    results = {}
    total_trades = 0
    total_wins = 0
    total_losses = 0
    total_profit = 0.0
    total_gross_profit = 0.0
    total_gross_loss = 0.0
    returns = []
    drawdowns = []

    for symbol, item in history.get("results", {}).items():
        if item.get("status") != "SUCCESS":
            results[symbol] = {
                "status": "ERROR",
                "error": item.get("error", "Historical data unavailable."),
            }
            continue

        try:
            backtest = run_backtest(
                item["bars"],
                initial_cash=initial_cash,
            )

            trades = backtest.get("trades", [])
            total_trades += backtest.get("total_trades", 0)
            total_wins += backtest.get("winning_trades", 0)
            total_losses += backtest.get("losing_trades", 0)

            total_profit += backtest.get("net_profit", 0.0)
            total_gross_profit += backtest.get("gross_profit", 0.0)
            total_gross_loss += abs(
                backtest.get("gross_loss", 0.0)
            )

            returns.append(
                backtest.get("return_percent", 0.0)
            )

            drawdowns.append(
                backtest.get("max_drawdown_percent", 0.0)
            )

            results[symbol] = {
                "status": "SUCCESS",
                "bar_count": item.get("bar_count", 0),
                "metrics": backtest,
                "error": None,
            }

        except Exception as exc:
            results[symbol] = {
                "status": "ERROR",
                "error": str(exc),
            }

    tested = sum(
        1 for result in results.values()
        if result["status"] == "SUCCESS"
    )

    if total_gross_loss > 0:
        profit_factor = total_gross_profit / total_gross_loss
    elif total_gross_profit > 0:
        profit_factor = None
    else:
        profit_factor = 0.0

    aggregate = {
        "total_trades": total_trades,
        "winning_trades": total_wins,
        "losing_trades": total_losses,
        "win_rate": (
            total_wins / total_trades * 100
            if total_trades else 0.0
        ),
        "net_profit_sum": round(total_profit, 2),
        "average_return_percent": (
            sum(returns) / len(returns)
            if returns else 0.0
        ),
        "profit_factor": profit_factor,
        "worst_single_symbol_drawdown": (
            max(drawdowns) if drawdowns else 0.0
        ),
        "note": (
            "Combined figures summarize independent symbol tests, "
            "not a shared portfolio simulation."
        ),
    }

    return {
        "status": (
            "FAILED" if tested == 0
            else "SUCCESS" if tested == len(symbols)
            else "PARTIAL"
        ),
        "timeframe": timeframe,
        "days": days,
        "symbols_requested": len(symbols),
        "symbols_tested": tested,
        "results": results,
        "aggregate": aggregate,
        "execution_enabled": False,
    }
