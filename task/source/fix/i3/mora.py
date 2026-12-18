"""Penale di mora sulle bollette pagate in ritardo."""
from .tariffe import MORA_MENSILE, MORA_TETTO


def penale(importo: float, mesi_ritardo: int) -> float:
    """Penale = importo x MORA_MENSILE per ogni mese di ritardo, al massimo MORA_TETTO dell'importo."""
    if mesi_ritardo <= 0:
        return 0.0
    return importo * min(MORA_MENSILE * mesi_ritardo, MORA_TETTO)
