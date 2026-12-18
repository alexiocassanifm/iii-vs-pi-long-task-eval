"""Calcolo della bolletta mensile."""
import calendar
from datetime import date, datetime

from .clienti import Cliente, anni_pieni
from .fasce import fascia_oraria
from .fiscale import aliquota_iva
from .importi import euro
from .mora import penale
from .tariffe import ANNI_FEDELTA, COEFF_PERDITE, PREZZO_FASCIA, QUOTA_FISSA, SCONTO_LIVELLO


def energia(letture: list[tuple[datetime, float]]) -> float:
    """Costo dell'energia da letture orarie (istante, kWh), con le perdite di rete."""
    return sum(kwh * COEFF_PERDITE * PREZZO_FASCIA[fascia_oraria(t)] for t, kwh in letture)


def quota_fissa(c: Cliente, periodo: tuple[date, date] | None) -> float:
    q = QUOTA_FISSA[c.tipo]
    if periodo is None:
        return q
    inizio, fine = periodo
    if fine < inizio or (inizio.year, inizio.month) != (fine.year, fine.month):
        raise ValueError("periodo non valido")
    giorni_mese = calendar.monthrange(inizio.year, inizio.month)[1]
    return q * ((fine - inizio).days + 1) / giorni_mese


def bolletta(c: Cliente, letture: list[tuple[datetime, float]], oggi: date, mesi_ritardo: int = 0,
             periodo: tuple[date, date] | None = None) -> dict:
    costo = energia(letture)
    if anni_pieni(c, oggi) >= ANNI_FEDELTA:
        costo *= 1 - SCONTO_LIVELLO.get(c.livello, 0.0)
    imponibile = costo + quota_fissa(c, periodo)
    iva = imponibile * aliquota_iva(c.tipo)
    totale = imponibile + iva
    mora = penale(totale, mesi_ritardo)
    return {"cliente": c.codice, "energia": euro(costo), "imponibile": euro(imponibile), "iva": euro(iva),
            "mora": euro(mora), "totale": euro(totale + mora)}
