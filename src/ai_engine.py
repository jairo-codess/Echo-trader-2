
# Commit message: Validate signals before AI ranking

import math

from src.market_regime import classify_watchlist_regime
from src.signal_validator import validate_signal


def _number(value):
    if isinstance(value, bool):
        return None

    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError, OverflowError):
        return None


def score_opportunity(result, regime):
    decision = str(result.get("decision", "")).upper()

    if decision not in ("LONG", "SHORT"):
        return {
            "qualified": False,
            "score": 0,
            "reason": "Scanner did not identify a directional setup.",
        }

    if result.get("feed_used") != "IEX":
        return {
            "qualified": False,
            "score": 0,
            "reason": "Signal must use IEX market data.",
        }

    if result.get("data_status") != "LIVE":
        return {
            "qualified": False,
            "score": 0,
            "reason": "Market data is not live.",
        }

    if result.get("volume_confirmed") is not True:
        return {
            "qualified": False,
            "score": 0,
            "reason": "Volume confirmation failed.",
        }

    votes = result.get(
        "bullish_votes" if decision == "LONG" else "bearish_votes"
    )

    if _number(votes) != 3:
        return {
            "qualified": False,
            "score": 0,
            "reason": "Three matching indicator votes are required.",
        }

    price = _number(result.get("price"))
    ema_9 = _number(result.get("ema_9"))
    ema_21 = _number(result.get("ema_21"))
    rsi = _number(result.get("rsi"))
    volume_ratio = _number(result.get("volume_ratio"))

    if None in (price, ema_9, ema_21, rsi, volume_ratio):
        return {
            "qualified": False,
            "score": 0,
            "reason": "One or more indicators are invalid.",
        }

    if price <= 0 or ema_9 <= 0 or ema_21 <= 0:
        return {
            "qualified": False,
            "score": 0,
            "reason": "Price and EMA values must be positive.",
        }

    if not 0 <= rsi <= 100 or volume_ratio <= 0:
        return {
            "qualified": False,
            "score": 0,
            "reason": "RSI or volume ratio is outside valid limits.",
        }

    if decision == "LONG" and ema_9 <= ema_21:
        return {
            "qualified": False,
            "score": 0,
            "reason": "LONG requires bullish EMA alignment.",
        }

    if decision == "SHORT" and ema_9 >= ema_21:
        return {
            "qualified": False,
            "score": 0,
            "reason": "SHORT requires bearish EMA alignment.",
        }

    score = 40

    # Relative volume: maximum 25 points.
    score += min(volume_ratio * 10, 25)

    # EMA trend strength: maximum 15 points.
    ema_strength = abs(ema_9 - ema_21) / price * 100
    score += min(ema_strength * 10, 15)

    # RSI momentum: maximum 20 points.
    if decision == "LONG":
        if 50 <= rsi <= 65:
            score += 20
        elif 45 <= rsi < 50 or 65 < rsi <= 70:
            score += 12
        elif 40 <= rsi < 45:
            score += 5

    elif decision == "SHORT":
        if 35 <= rsi <= 50:
            score += 20
        elif 30 <= rsi < 35 or 50 < rsi <= 55:
            score += 12
        elif 55 < rsi <= 60:
            score += 5

    # Market regime adjustment.
    if decision == "LONG" and regime == "BULLISH":
        score += 10
    elif decision == "SHORT" and regime == "BEARISH":
        score += 10
    elif regime == "MIXED":
        score -= 5
    elif regime in ("BULLISH", "BEARISH"):
        score -= 10

    score = max(0, min(round(score), 100))

    return {
        "qualified": True,
        "score": score,
        "reason": "Signal passed scoring requirements.",
        "decision": decision,
    }


def rank_opportunities(results, market_status=None):
    results = results or []

    regime_data = classify_watchlist_regime(
        results,
        market_status,
    )

    regime = regime_data.get("regime", "UNKNOWN")

    ranked = []
    rejected = []

    for result in results:
        validation = validate_signal(result, market_status)

        if not validation["valid"]:
            rejected.append({
                "symbol": result.get("symbol", "UNKNOWN")
                if isinstance(result, dict) else "UNKNOWN",
                "reason": validation["reason"],
            })
            continue

        scoring = score_opportunity(result, regime)

        if not scoring["qualified"]:
            rejected.append({
                "symbol": result.get("symbol", "UNKNOWN"),
                "reason": scoring["reason"],
            })
            continue

        ranked.append({
            **result,
            **scoring,
            "validation": validation,
        })

    ranked.sort(
        key=lambda item: item["score"],
        reverse=True,
    )

    return {
        "regime": regime,
        "ranked": ranked,
        "qualified_count": len(ranked),
        "rejected": rejected,
        "all_results": results,
    }
