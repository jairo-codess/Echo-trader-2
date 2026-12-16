
def classify_watchlist_regime(results, market_status=None):
    """
    Estimates the current regime from eligible watchlist signals.
    This is watchlist breadth, not a broad-market index prediction.
    """

    market_status = market_status or {}
    session = market_status.get("session", "UNKNOWN")

    base = {
        "regime": "UNCONFIRMED",
        "description": "Not enough reliable data to classify conditions.",
        "eligible_symbols": 0,
        "bullish_symbols": 0,
        "bearish_symbols": 0,
        "neutral_symbols": 0,
        "bullish_breadth": 0.0,
        "bearish_breadth": 0.0,
    }

    if session != "REGULAR":
        base["regime"] = "MARKET CLOSED"
        base["description"] = (
            "Watchlist regime classification requires regular market hours."
        )
        return base

    eligible = []

    for item in results or []:
        if (
            item.get("data_status") != "LIVE"
            or item.get("feed_used") != "IEX"
        ):
            continue

        try:
            bullish = int(item.get("bullish_votes", 0))
            bearish = int(item.get("bearish_votes", 0))
        except (TypeError, ValueError):
            continue

        eligible.append({
            "symbol": item.get("symbol", "UNKNOWN"),
            "bullish": bullish,
            "bearish": bearish,
        })

    count = len(eligible)
    base["eligible_symbols"] = count

    if count < 3:
        base["description"] = (
            "At least three symbols with valid live IEX data "
            "are required."
        )
        return base

    bullish_count = sum(
        1 for item in eligible
        if item["bullish"] > item["bearish"]
    )

    bearish_count = sum(
        1 for item in eligible
        if item["bearish"] > item["bullish"]
    )

    neutral_count = count - bullish_count - bearish_count

    bullish_breadth = bullish_count / count
    bearish_breadth = bearish_count / count

    base.update({
        "bullish_symbols": bullish_count,
        "bearish_symbols": bearish_count,
        "neutral_symbols": neutral_count,
        "bullish_breadth": round(bullish_breadth, 3),
        "bearish_breadth": round(bearish_breadth, 3),
    })

    if bullish_breadth >= 0.60:
        base["regime"] = "BULLISH"
        base["description"] = (
            "Most eligible watchlist stocks show bullish indicator breadth."
        )

    elif bearish_breadth >= 0.60:
        base["regime"] = "BEARISH"
        base["description"] = (
            "Most eligible watchlist stocks show bearish indicator breadth."
        )

    else:
        base["regime"] = "MIXED"
        base["description"] = (
            "Watchlist direction is mixed. Selectivity is recommended."
        )

    return base
