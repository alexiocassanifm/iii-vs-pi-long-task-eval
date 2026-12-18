"""Calcolo della bolletta mensile."""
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


def bolletta(c: Cliente, letture: list[tuple[datetime, float]], oggi: date, mesi_ritardo: int = 0) -> dict:
    costo = energia(letture)
    if anni_pieni(c, oggi) >= ANNI_FEDELTA:
        costo *= 1 - SCONTO_LIVELLO.get(c.livello, 0.0)
    imponibile = costo + QUOTA_FISSA[c.tipo]
    iva = imponibile * aliquota_iva(c.tipo)
    totale = imponibile + iva
    mora = penale(totale, mesi_ritardo)
    return {"cliente": c.codice, "energia": euro(costo), "imponibile": euro(imponibile), "iva": euro(iva),
            "mora": euro(mora), "totale": euro(totale + mora)}
