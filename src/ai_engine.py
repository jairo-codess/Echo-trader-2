
from src.market_regime import classify_watchlist_regime


def score_opportunity(result, regime):
    decision = str(result.get("decision", "NO TRADE")).upper()

    if decision not in ("LONG", "SHORT"):
        return {
            "qualified": False,
            "score": 0,
            "reason": "Scanner did not identify a directional setup."
        }

    if result.get("feed_used") != "IEX" or result.get("data_status") != "LIVE":
        return {
            "qualified": False,
            "score": 0,
            "reason": "Only live IEX data can qualify."
        }

    if not result.get("volume_confirmed", False):
        return {
            "qualified": False,
            "score": 0,
            "reason": "Volume confirmation failed."
        }

    try:
        bullish = int(result.get("bullish_votes", 0))
        bearish = int(result.get("bearish_votes", 0))
        volume_ratio = float(result.get("volume_ratio", 0))
        rsi = float(result.get("rsi", 0))
        price = float(result.get("price", 0))
        ema_9 = float(result.get("ema_9", 0))
        ema_21 = float(result.get("ema_21", 0))
    except (TypeError, ValueError):
        return {
            "qualified": False,
            "score": 0,
            "reason": "Required indicator values are invalid."
        }

    if price <= 0 or volume_ratio < 1:
        return {
            "qualified": False,
            "score": 0,
            "reason": "Price or volume data failed validation."
        }

    if decision == "LONG" and bullish != 3:
        return {
            "qualified": False,
            "score": 0,
            "reason": "Bullish indicator agreement is incomplete."
        }

    if decision == "SHORT" and bearish != 3:
        return {
            "qualified": False,
            "score": 0,
            "reason": "Bearish indicator agreement is incomplete."
        }

    score = 40.0
    reasons = ["All three indicators agree."]

    volume_points = min(25, max(0, (volume_ratio - 1) * 25))
    score += volume_points
    reasons.append(f"Relative volume is {volume_ratio:.2f}x average.")

    trend_strength = abs(ema_9 - ema_21) / price
    score += min(15, trend_strength * 1000)
    reasons.append("EMA trend alignment is present.")

    if decision == "LONG":
        if 52 <= rsi <= 68:
            score += 20
        elif 50 < rsi < 75:
            score += 12
        else:
            score += 5
    else:
        if 32 <= rsi <= 48:
            score += 20
        elif 25 < rsi < 50:
            score += 12
        else:
            score += 5

    reasons.append(f"RSI is {rsi:.2f}.")

    if decision == "LONG" and regime == "BULLISH":
        score += 10
        reasons.append("Setup agrees with bullish watchlist breadth.")
    elif decision == "SHORT" and regime == "BEARISH":
        score += 10
        reasons.append("Setup agrees with bearish watchlist breadth.")
    elif regime in ("BULLISH", "BEARISH"):
        score -= 10
        reasons.append("Setup conflicts with watchlist breadth.")
    else:
        reasons.append("Watchlist regime is not strongly directional.")

    score = round(max(0, min(100, score)), 1)

    if decision == "SHORT":
        reasons.append("Short selling remains blocked by current risk controls.")

    return {
        "qualified": True,
        "score": score,
        "reason": " ".join(reasons)
    }


def rank_opportunities(results, market_status=None):
    regime_data = classify_watchlist_regime(results, market_status)
    ranked = []

    for original in results or []:
        item = dict(original)
        evaluation = score_opportunity(item, regime_data["regime"])

        item["opportunity_score"] = evaluation["score"]
        item["opportunity_qualified"] = evaluation["qualified"]
        item["opportunity_reason"] = evaluation["reason"]

        ranked.append(item)

    qualified = [
        item for item in ranked
        if item["opportunity_qualified"]
    ]

    qualified.sort(
        key=lambda item: item["opportunity_score"],
        reverse=True
    )

    for index, item in enumerate(qualified, start=1):
        item["opportunity_rank"] = index

    return {
        "regime": regime_data,
        "ranked_opportunities": qualified,
        "all_results": ranked,
        "qualified_count": len(qualified),
        "status": (
            "QUALIFIED OPPORTUNITIES FOUND"
            if qualified
            else "NO QUALIFIED OPPORTUNITIES"
        )
    }
