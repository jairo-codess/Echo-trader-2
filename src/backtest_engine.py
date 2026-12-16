
import math
import pandas as pd


# ---------------------------------------------
# BACKTEST SETTINGS
# ---------------------------------------------

DEFAULT_INITIAL_CASH = 10_000.0

RISK_PER_TRADE = 0.005
MAX_POSITION_FRACTION = 0.10

STOP_LOSS_PERCENT = 0.01
TAKE_PROFIT_PERCENT = 0.02

FEE_RATE = 0.001
SLIPPAGE_RATE = 0.0005


# ---------------------------------------------
# VALIDATION
# ---------------------------------------------

def _number(value):
    if isinstance(value, bool):
        return None

    try:
        result = float(value)

        if math.isfinite(result):
            return result

    except (TypeError, ValueError, OverflowError):
        pass

    return None


def _prepare_data(bars):
    if not isinstance(bars, pd.DataFrame):
        raise ValueError("Historical bars must be a DataFrame.")

    required = ["open", "high", "low", "close", "volume"]

    if any(column not in bars.columns for column in required):
        raise ValueError("Historical OHLCV columns are missing.")

    data = bars.copy()

    for column in required:
        data[column] = pd.to_numeric(
            data[column],
            errors="coerce",
        )

    data = data.dropna(subset=required)

    if len(data) < 30:
        raise ValueError(
            "At least 30 valid candles are required."
        )

    if (data[["open", "high", "low", "close"]] <= 0).any().any():
        raise ValueError("Prices must be positive.")

    if (data["volume"] < 0).any():
        raise ValueError("Volume cannot be negative.")

    if (data["high"] < data["low"]).any():
        raise ValueError("Invalid candle high/low values.")

    if (
        (data["high"] < data["open"])
        | (data["high"] < data["close"])
        | (data["low"] > data["open"])
        | (data["low"] > data["close"])
    ).any():
        raise ValueError("Invalid OHLC candle structure.")

    return data.reset_index(drop=True)


# ---------------------------------------------
# INDICATORS
# ---------------------------------------------

def calculate_indicators(bars):
    data = _prepare_data(bars)

    data["ema_9"] = data["close"].ewm(
        span=9,
        adjust=False,
    ).mean()

    data["ema_21"] = data["close"].ewm(
        span=21,
        adjust=False,
    ).mean()

    delta = data["close"].diff()

    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)

    avg_gain = gains.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14,
    ).mean()

    avg_loss = losses.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14,
    ).mean()

    rs = avg_gain / avg_loss.replace(0, float("nan"))

    data["rsi"] = 100 - (100 / (1 + rs))

    data.loc[
        (avg_loss == 0) & (avg_gain > 0),
        "rsi"
    ] = 100

    data.loc[
        (avg_gain == 0) & (avg_loss > 0),
        "rsi"
    ] = 0

    data.loc[
        (avg_gain == 0) & (avg_loss == 0),
        "rsi"
    ] = 50

    data["average_volume"] = data["volume"].rolling(
        20,
        min_periods=20,
    ).mean()

    data["volume_ratio"] = (
        data["volume"] / data["average_volume"].replace(0, float("nan"))
    )

    data["signal"] = "NO TRADE"

    long_condition = (
        (data["ema_9"] > data["ema_21"])
        & (data["rsi"] >= 50)
        & (data["rsi"] <= 65)
        & (data["volume_ratio"] >= 1.0)
    )

    data.loc[long_condition, "signal"] = "LONG"

    return data


# ---------------------------------------------
# BACKTEST ENGINE
# ---------------------------------------------

def run_backtest(
    bars,
    initial_cash=DEFAULT_INITIAL_CASH,
    risk_fraction=RISK_PER_TRADE,
    max_position_fraction=MAX_POSITION_FRACTION,
    stop_percent=STOP_LOSS_PERCENT,
    target_percent=TAKE_PROFIT_PERCENT,
    fee_rate=FEE_RATE,
    slippage_rate=SLIPPAGE_RATE,
):
    settings = {
        "initial_cash": initial_cash,
        "risk_fraction": risk_fraction,
        "max_position_fraction": max_position_fraction,
        "stop_percent": stop_percent,
        "target_percent": target_percent,
        "fee_rate": fee_rate,
        "slippage_rate": slippage_rate,
    }

    for name, value in settings.items():
        if _number(value) is None:
            raise ValueError(f"Invalid setting: {name}")

    initial_cash = float(initial_cash)
    risk_fraction = float(risk_fraction)
    max_position_fraction = float(max_position_fraction)
    stop_percent = float(stop_percent)
    target_percent = float(target_percent)
    fee_rate = float(fee_rate)
    slippage_rate = float(slippage_rate)

    if initial_cash <= 0:
        raise ValueError("Initial cash must be positive.")

    if not 0 < risk_fraction <= 0.01:
        raise ValueError("Risk fraction must be above 0 and at most 1%.")

    if not 0 < max_position_fraction <= 0.50:
        raise ValueError("Position fraction must be above 0 and at most 50%.")

    if not 0 < stop_percent < 1:
        raise ValueError("Invalid stop percentage.")

    if not 0 < target_percent < 1:
        raise ValueError("Invalid target percentage.")

    if not 0 <= fee_rate < 0.05:
        raise ValueError("Invalid fee rate.")

    if not 0 <= slippage_rate < 0.05:
        raise ValueError("Invalid slippage rate.")

    data = calculate_indicators(bars)

    cash = initial_cash
    position = None

    trades = []
    equity_curve = []

    for index in range(21, len(data)):
        candle = data.iloc[index]

        previous = data.iloc[index - 1]

        close = float(candle["close"])
        high = float(candle["high"])
        low = float(candle["low"])
        open_price = float(candle["open"])

        timestamp = str(candle.name)

        # -------------------------------------
        # MANAGE OPEN POSITION
        # -------------------------------------

        if position is not None:
            exit_reason = None
            raw_exit = None

            stop_hit = low <= position["stop_price"]
            target_hit = high >= position["target_price"]

            # Conservative assumption if both are touched.
            if stop_hit:
                raw_exit = position["stop_price"]
                exit_reason = "STOP LOSS"

            elif target_hit:
                raw_exit = position["target_price"]
                exit_reason = "TAKE PROFIT"

            elif previous["signal"] != "LONG":
                raw_exit = open_price
                exit_reason = "SIGNAL EXIT"

            if raw_exit is not None:
                exit_price = raw_exit * (1 - slippage_rate)

                exit_value = (
                    position["quantity"] * exit_price
                )

                exit_fee = exit_value * fee_rate

                cash += exit_value - exit_fee

                total_fees = (
                    position["entry_fee"] + exit_fee
                )

                pnl = (
                    (exit_price - position["entry_price"])
                    * position["quantity"]
                    - total_fees
                )

                trades.append({
                    "entry_time": position["entry_time"],
                    "exit_time": timestamp,
                    "side": "LONG",
                    "entry_price": position["entry_price"],
                    "exit_price": exit_price,
                    "quantity": position["quantity"],
                    "pnl": pnl,
                    "fees": total_fees,
                    "return_percent": (
                        pnl / position["entry_cost"] * 100
                    ),
                    "exit_reason": exit_reason,
                })

                position = None

        # -------------------------------------
        # OPEN NEW POSITION
        # -------------------------------------

        if (
            position is None
            and previous["signal"] == "LONG"
            and cash > 0
        ):
            entry_price = open_price * (1 + slippage_rate)

            equity = cash

            risk_amount = equity * risk_fraction

            risk_per_share = entry_price * stop_percent

            quantity_by_risk = (
                risk_amount / risk_per_share
            )

            quantity_by_size = (
                equity * max_position_fraction / entry_price
            )

            quantity_by_cash = (
                cash / (entry_price * (1 + fee_rate))
            )

            quantity = min(
                quantity_by_risk,
                quantity_by_size,
                quantity_by_cash,
            )

            if quantity > 0 and math.isfinite(quantity):
                entry_value = quantity * entry_price
                entry_fee = entry_value * fee_rate

                total_cost = entry_value + entry_fee

                if total_cost <= cash:
                    cash -= total_cost

                    position = {
                        "entry_time": timestamp,
                        "entry_price": entry_price,
                        "entry_cost": total_cost,
                        "entry_fee": entry_fee,
                        "quantity": quantity,
                        "stop_price": entry_price * (1 - stop_percent),
                        "target_price": entry_price * (1 + target_percent),
                    }

        # -------------------------------------
        # EQUITY TRACKING
        # -------------------------------------

        unrealized = 0.0

        if position is not None:
            unrealized = (
                (close - position["entry_price"])
                * position["quantity"]
            )

        equity = cash + (
            position["quantity"] * close
            if position is not None
            else 0
        )

        equity_curve.append({
            "timestamp": timestamp,
            "equity": equity,
            "cash": cash,
            "unrealized_pnl": unrealized,
        })

    # -----------------------------------------
    # CLOSE REMAINING POSITION AT FINAL CLOSE
    # -----------------------------------------

    if position is not None:
        final_close = float(data.iloc[-1]["close"])

        exit_price = final_close * (1 - slippage_rate)

        exit_value = position["quantity"] * exit_price

        exit_fee = exit_value * fee_rate

        cash += exit_value - exit_fee

        total_fees = position["entry_fee"] + exit_fee

        pnl = (
            (exit_price - position["entry_price"])
            * position["quantity"]
            - total_fees
        )

        trades.append({
            "entry_time": position["entry_time"],
            "exit_time": str(data.iloc[-1].name),
            "side": "LONG",
            "entry_price": position["entry_price"],
            "exit_price": exit_price,
            "quantity": position["quantity"],
            "pnl": pnl,
            "fees": total_fees,
            "return_percent": (
                pnl / position["entry_cost"] * 100
            ),
            "exit_reason": "END OF DATA",
        })

        position = None

    # -----------------------------------------
    # PERFORMANCE METRICS
    # -----------------------------------------

    final_equity = cash

    wins = [trade for trade in trades if trade["pnl"] > 0]
    losses = [trade for trade in trades if trade["pnl"] < 0]

    gross_profit = sum(trade["pnl"] for trade in wins)
    gross_loss = abs(sum(trade["pnl"] for trade in losses))

    win_rate = (
        len(wins) / len(trades) * 100
        if trades else 0
    )

    profit_factor = (
        gross_profit / gross_loss
        if gross_loss > 0
        else None
    )

    peak = initial_cash
    max_drawdown = 0.0

    for point in equity_curve:
        peak = max(peak, point["equity"])

        if peak > 0:
            drawdown = (
                (peak - point["equity"]) / peak * 100
            )

            max_drawdown = max(
                max_drawdown,
                drawdown,
            )

    return {
        "status": "COMPLETED",
        "initial_cash": initial_cash,
        "final_equity": final_equity,
        "net_profit": final_equity - initial_cash,
        "return_percent": (
            (final_equity / initial_cash - 1) * 100
        ),
        "total_trades": len(trades),
        "winning_trades": len(wins),
        "losing_trades": len(losses),
        "win_rate": win_rate,
        "gross_profit": gross_profit,
        "gross_loss": gross_loss,
        "profit_factor": profit_factor,
        "max_drawdown_percent": max_drawdown,
        "trades": trades,
        "equity_curve": equity_curve,
        "settings": settings,
        "execution_enabled": False,
    }
