
MAX_RISK_PER_TRADE = 0.01
MAX_DAILY_LOSS = 0.03
MAX_ACCOUNT_DRAWDOWN = 0.10
MIN_CONFIDENCE = 75

def evaluate_trade(
    confidence,
    account_equity,
    daily_loss,
    drawdown,
    entry_price,
    stop_price
):
    if confidence < MIN_CONFIDENCE:
        return {"approved": False, "reason": "Confidence too low"}

    if account_equity <= 0:
        return {"approved": False, "reason": "Invalid account equity"}

    if daily_loss >= MAX_DAILY_LOSS:
        return {"approved": False, "reason": "Daily loss limit reached"}

    if drawdown >= MAX_ACCOUNT_DRAWDOWN:
        return {"approved": False, "reason": "Maximum drawdown reached"}

    if entry_price <= 0 or stop_price <= 0:
        return {"approved": False, "reason": "Invalid prices"}

    risk_per_share = abs(entry_price - stop_price)

    if risk_per_share <= 0:
        return {"approved": False, "reason": "Invalid stop distance"}

    max_loss = account_equity * MAX_RISK_PER_TRADE
    shares = int(max_loss / risk_per_share)

    if shares < 1:
        return {"approved": False, "reason": "Position too small"}

    return {
        "approved": True,
        "reason": "Passed initial risk checks",
        "shares": shares,
        "maximum_planned_loss": shares * risk_per_share
    }
