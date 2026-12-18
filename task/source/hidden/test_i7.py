import os, sys, unittest
from datetime import date, datetime
sys.path.insert(0, os.environ.get("T2_APP", "/app"))
from brentaluce.fasce import fascia_oraria


class I7(unittest.TestCase):
    def test_pasquetta_anni_diversi(self):
        for d in (date(2026, 4, 6), date(2027, 3, 29), date(2028, 4, 17), date(2030, 4, 22), date(2035, 3, 26)):
            self.assertEqual(fascia_oraria(datetime(d.year, d.month, d.day, 10)), "F3", d)

    def test_festivi_fissi_feriali(self):
        for d in (date(2028, 4, 25), date(2027, 6, 2), date(2026, 12, 8), date(2026, 1, 6), date(2026, 5, 1),
                  date(2029, 8, 15), date(2028, 12, 26), date(2027, 11, 1)):
            self.assertEqual(fascia_oraria(datetime(d.year, d.month, d.day, 10)), "F3", d)

    def test_giorni_normali_invariati(self):
        self.assertEqual(fascia_oraria(datetime(2027, 3, 30, 10)), "F1")   # martedì dopo Pasquetta
        self.assertEqual(fascia_oraria(datetime(2026, 4, 7, 20)), "F2")
        self.assertEqual(fascia_oraria(datetime(2026, 4, 24, 10)), "F1")
        self.assertEqual(fascia_oraria(datetime(2026, 4, 4, 10)), "F2")    # sabato prima di Pasqua


if __name__ == "__main__":
    unittest.main()
