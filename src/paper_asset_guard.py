
import math


def validate_paper_asset(client, symbol, quantity):
    symbol = str(symbol).strip().upper()

    if not symbol or not symbol.isalnum():
        return {
            "approved": False,
            "reason": "Invalid symbol.",
        }

    if isinstance(quantity, bool):
        return {
            "approved": False,
            "reason": "Invalid quantity.",
        }

    try:
        quantity = float(quantity)

        if not math.isfinite(quantity) or quantity <= 0:
            raise ValueError()

    except (TypeError, ValueError):
        return {
            "approved": False,
            "reason": "Invalid quantity.",
        }

    try:
        asset = client.get_asset(symbol)

        if not getattr(asset, "tradable", False):
            return {
                "approved": False,
                "reason": "Asset is not tradable.",
            }

        if not getattr(asset, "status", "") == "active":
            return {
                "approved": False,
                "reason": "Asset is not active.",
            }

        fractional = not quantity.is_integer()

        if fractional and not getattr(asset, "fractionable", False):
            return {
                "approved": False,
                "reason": "Fractional quantity is not supported.",
            }

        return {
            "approved": True,
            "symbol": symbol,
            "fractional_quantity": fractional,
            "paper_only": True,
        }

    except Exception as exc:
        return {
            "approved": False,
            "reason": f"Asset validation failed: {exc}",
        }
