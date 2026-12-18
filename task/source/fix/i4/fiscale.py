"""IVA sulle bollette luce."""
ALIQUOTA = {"domestico": 0.10, "azienda": 0.22}


def aliquota_iva(tipo_cliente: str) -> float:
    if tipo_cliente not in ALIQUOTA:
        raise ValueError(f"tipo cliente sconosciuto: {tipo_cliente}")
    return ALIQUOTA[tipo_cliente]
