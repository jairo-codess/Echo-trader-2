
# Commit message: Integrate volatility filtering into AI ranking

import math

from src.market_regime import classify_watchlist_regime
from src.signal_validator import validate_signal
from src.market_confirmation import (
    analyze_market_confirmation,
    confirm_trade_direction,
)
from src.volatility_engine import volatility_trade_filter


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
            "reason": "Invalid RSI or volume ratio.",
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

    else:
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
        "reason": "Passed opportunity scoring.",
        "decision": decision,
    }


def rank_opportunities(results, market_status=None):
    if not isinstance(results, (list, tuple)):
        results = []

    results = list(results)

    market_status = (
        market_status if isinstance(market_status, dict) else {}
    )

    regime_data = classify_watchlist_regime(
        results,
        market_status,
    )

    regime = regime_data.get("regime", "UNKNOWN")

    # Check the broader market once per ranking cycle.
    confirmation = analyze_market_confirmation(market_status)

    ranked = []
    rejected = []

    for result in results:
        if not isinstance(result, dict):
            rejected.append({
                "symbol": "UNKNOWN",
                "reason": "Invalid scanner result.",
            })
            continue

        symbol = result.get("symbol", "UNKNOWN")

        # Validate the individual signal first.
        validation = validate_signal(result, market_status)

        if not validation["valid"]:
            rejected.append({
                "symbol": symbol,
                "reason": validation["reason"],
            })
            continue

        decision = str(result.get("decision", "")).upper()

        if decision == "NO TRADE":
            rejected.append({
                "symbol": symbol,
                "reason": "Scanner identified no trade.",
            })
            continue

        # Require volatility information to be available.
        volatility = result.get("volatility")

        if not isinstance(volatility, dict):
            rejected.append({
                "symbol": symbol,
                "reason": "Volatility analysis is missing.",
            })
            continue

        # Reject elevated, extreme, unavailable, or invalid volatility.
        volatility_check = volatility_trade_filter(volatility)

        if not isinstance(volatility_check, dict):
            rejected.append({
                "symbol": symbol,
                "reason": "Volatility filter returned an invalid result.",
            })
            continue

        if not volatility_check.get("approved", False):
            rejected.append({
                "symbol": symbol,
                "reason": volatility_check.get(
                    "reason",
                    "Volatility filter rejected this opportunity.",
                ),
            })
            continue

        # Require SPY and QQQ to confirm direction.
        direction_check = confirm_trade_direction(
            decision,
            confirmation,
        )

        if not direction_check["approved"]:
            rejected.append({
                "symbol": symbol,
                "reason": direction_check["reason"],
            })
            continue

        scoring = score_opportunity(result, regime)

        if not scoring["qualified"]:
            rejected.append({
                "symbol": symbol,
                "reason": scoring["reason"],
            })
            continue

        ranked.append({
            **result,
            **scoring,
            "validation": validation,
            "volatility_filter": volatility_check,
            "market_confirmation": direction_check,
        })

    ranked.sort(
        key=lambda item: item["score"],
        reverse=True,
    )

    volatility_rejected = sum(
        1 for item in rejected
        if "volatility" in item.get("reason", "").lower()
    )

    return {
        "regime": regime,
        "market_confirmation": confirmation,
        "ranked": ranked,
        "qualified_count": len(ranked),
        "rejected": rejected,
        "volatility_rejected_count": volatility_rejected,
        "all_results": results,
        "status": (
            "READY" if ranked else "NO QUALIFIED OPPORTUNITIES"
        ),
    }
