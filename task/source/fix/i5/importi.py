"""Arrotondamento degli importi in bolletta."""
from decimal import ROUND_HALF_UP, Decimal


def euro(x: float) -> float:
    """Arrotonda al centesimo, metà per eccesso (0,125 -> 0,13), come richiesto dal regolamento di fatturazione."""
    return float(Decimal(repr(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
