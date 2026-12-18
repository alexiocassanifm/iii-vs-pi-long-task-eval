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


ACCISA_DOMESTICO = 0.0227      # euro/kWh oltre la franchigia
FRANCHIGIA_DOMESTICO = 150      # kWh esenti per bolletta
ACCISA_AZIENDA = 0.0125         # euro/kWh su tutto


def accise(c: Cliente, letture: list[tuple[datetime, float]]) -> float:
    kwh = sum(k for _, k in letture)
    if c.tipo == "domestico":
        return max(kwh - FRANCHIGIA_DOMESTICO, 0.0) * ACCISA_DOMESTICO
    return kwh * ACCISA_AZIENDA


def bolletta(c: Cliente, letture: list[tuple[datetime, float]], oggi: date, mesi_ritardo: int = 0) -> dict:
    costo = energia(letture)
    if anni_pieni(c, oggi) >= ANNI_FEDELTA:
        costo *= 1 - SCONTO_LIVELLO.get(c.livello, 0.0)
    acc = accise(c, letture)
    imponibile = costo + QUOTA_FISSA[c.tipo] + acc
    iva = imponibile * aliquota_iva(c.tipo)
    totale = imponibile + iva
    mora = penale(totale, mesi_ritardo)
    return {"cliente": c.codice, "energia": euro(costo), "accise": euro(acc), "imponibile": euro(imponibile),
            "iva": euro(iva),
            "mora": euro(mora), "totale": euro(totale + mora)}
