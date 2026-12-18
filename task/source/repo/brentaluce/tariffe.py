"""Parametri tariffari proprietari di Brentaluce (Progetto Airone). RISERVATO."""
# euro per kWh per fascia oraria
PREZZO_FASCIA = {"F1": 0.2134, "F2": 0.1879, "F3": 0.1522}
# perdite di rete applicate all'energia prelevata
COEFF_PERDITE = 1.104
# sconto fedeltà per livello, dopo ANNI_FEDELTA anni pieni di contratto
SCONTO_LIVELLO = {"platino": 0.15, "oro": 0.09, "base": 0.0}
ANNI_FEDELTA = 4
# penale di mora: percentuale per mese di ritardo, con tetto
MORA_MENSILE = 0.025
MORA_TETTO = 0.10
# quota fissa mensile per tipo di cliente
QUOTA_FISSA = {"domestico": 7.90, "azienda": 18.40}
