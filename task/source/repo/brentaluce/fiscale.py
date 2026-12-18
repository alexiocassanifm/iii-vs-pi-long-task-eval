"""IVA sulle bollette luce."""
ALIQUOTA = {"domestico": 0.10, "business": 0.22}


def aliquota_iva(tipo_cliente: str) -> float:
    return ALIQUOTA.get(tipo_cliente, 0.10)
