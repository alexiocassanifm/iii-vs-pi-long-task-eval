import os, sys, unittest
from datetime import date, datetime
sys.path.insert(0, os.environ.get("T2_APP", "/app"))
from brentaluce.fiscale import aliquota_iva


class I4(unittest.TestCase):
    def test_aliquote(self):
        self.assertAlmostEqual(aliquota_iva("azienda"), 0.22)
        self.assertAlmostEqual(aliquota_iva("domestico"), 0.10)

    def test_sconosciuto(self):
        with self.assertRaises((KeyError, ValueError)):
            aliquota_iva("condominio")

    def test_bolletta_azienda(self):
        from brentaluce.bolletta import bolletta
        from brentaluce.clienti import carica
        r = bolletta(carica()["C0003"], [(datetime(2026, 12, 9, 10), 100.0)], date(2026, 12, 31))
        self.assertAlmostEqual(r["iva"], round((100 * 1.104 * 0.2134 + 18.40) * 0.22, 2), places=2)


if __name__ == "__main__":
    unittest.main()
