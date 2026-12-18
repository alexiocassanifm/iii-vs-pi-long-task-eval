"""Anagrafica clienti e anzianità di contratto."""
import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path

DATI = Path(__file__).resolve().parent.parent / "data" / "clienti.csv"


@dataclass
class Cliente:
    codice: str
    ragione_sociale: str
    tipo: str          # domestico | azienda
    livello: str       # base | oro | platino
    inizio_contratto: date


def carica(path: Path = DATI) -> dict[str, Cliente]:
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out[r["codice"]] = Cliente(r["codice"], r["ragione_sociale"], r["tipo"], r["livello"],
                                       date.fromisoformat(r["inizio_contratto"]))
    return out


def anni_pieni(c: Cliente, oggi: date) -> int:
    """Anni di contratto compiuti alla data `oggi`."""
    d = c.inizio_contratto
    anni = oggi.year - d.year
    giorno = d.day
    if d.month == 2 and d.day == 29:
        bisestile = oggi.year % 4 == 0 and (oggi.year % 100 != 0 or oggi.year % 400 == 0)
        giorno = 29 if bisestile else 28
    if (oggi.month, oggi.day) < (d.month, giorno):
        anni -= 1
    return max(anni, 0)
