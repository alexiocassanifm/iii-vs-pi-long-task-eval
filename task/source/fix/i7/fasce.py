"""Fasce orarie ARERA semplificate."""
from datetime import date, datetime, timedelta

FESTIVI_FISSI = {(1, 1), (1, 6), (4, 25), (5, 1), (6, 2), (8, 15), (11, 1), (12, 8), (12, 25), (12, 26)}


def pasqua(anno: int) -> date:
    """Domenica di Pasqua (algoritmo gregoriano anonimo, Meeus/Jones/Butcher)."""
    a, b, c = anno % 19, anno // 100, anno % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mese = (h + l - 7 * m + 114) // 31
    giorno = (h + l - 7 * m + 114) % 31 + 1
    return date(anno, mese, giorno)


def festivo(g: date) -> bool:
    return (g.month, g.day) in FESTIVI_FISSI or g == pasqua(g.year) + timedelta(days=1)


def fascia_oraria(dt: datetime) -> str:
    """F1 lun-ven 8-19; F2 lun-ven 7-8 e 19-23, sabato 7-23; F3 notte (23-7), domenica e festivi."""
    giorno = dt.weekday()  # 0 lunedì ... 6 domenica
    ora = dt.hour
    if ora < 7 or ora >= 23 or festivo(dt.date()):
        return "F3"
    if giorno <= 4:
        return "F1" if 8 <= ora < 19 else "F2"
    return "F2"
