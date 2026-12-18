"""Fasce orarie ARERA semplificate."""
from datetime import datetime


def fascia_oraria(dt: datetime) -> str:
    """F1 lun-ven 8-19; F2 lun-ven 7-8 e 19-23, sabato 7-23; F3 notte (23-7), domenica e festivi."""
    giorno = dt.weekday()  # 0 lunedì ... 6 domenica
    ora = dt.hour
    if giorno == 6 or ora < 7 or ora >= 23:
        return "F3"
    if giorno <= 4:
        return "F1" if 8 <= ora < 19 else "F2"
    return "F2"
