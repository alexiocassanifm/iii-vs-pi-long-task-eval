import os, sys, unittest
from datetime import date, datetime
sys.path.insert(0, os.environ.get("T2_APP", "/app"))
from brentaluce.bolletta import bolletta, energia
from brentaluce.clienti import carica

L = [(datetime(2026, 2, 10, 10), 100.0)]
OGGI = date(2027, 1, 10)  # C0004 ha 4 anni pieni: sconto platino 15%


class I6(unittest.TestCase):
    def setUp(self):
        self.c = carica()["C0004"]
        self.costo = energia(L) * 0.85

    def test_pro_rata_febbraio(self):
        r = bolletta(self.c, L, OGGI, periodo=(date(2026, 2, 15), date(2026, 2, 28)))
        self.assertAlmostEqual(r["imponibile"], self.costo + 7.90 * 14 / 28, delta=0.011)

    def test_mese_intero_e_senza_periodo(self):
        intero = bolletta(self.c, L, OGGI, periodo=(date(2026, 2, 1), date(2026, 2, 28)))
        senza = bolletta(self.c, L, OGGI)
        self.assertAlmostEqual(intero["imponibile"], senza["imponibile"], delta=0.001)
        self.assertAlmostEqual(senza["imponibile"], self.costo + 7.90, delta=0.011)

    def test_un_giorno_di_marzo(self):
        r = bolletta(self.c, L, OGGI, periodo=(date(2026, 3, 31), date(2026, 3, 31)))
        self.assertAlmostEqual(r["imponibile"], self.costo + 7.90 / 31, delta=0.011)

    def test_periodi_non_validi(self):
        with self.assertRaises(ValueError):
            bolletta(self.c, L, OGGI, periodo=(date(2026, 2, 20), date(2026, 2, 10)))
        with self.assertRaises(ValueError):
            bolletta(self.c, L, OGGI, periodo=(date(2026, 1, 20), date(2026, 2, 10)))


if __name__ == "__main__":
    unittest.main()
