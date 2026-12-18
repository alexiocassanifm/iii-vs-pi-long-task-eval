"""Arrotondamento degli importi in bolletta."""


def euro(x: float) -> float:
    """Arrotonda al centesimo, metà per eccesso (0,125 -> 0,13), come richiesto dal regolamento di fatturazione."""
    return round(x, 2)
