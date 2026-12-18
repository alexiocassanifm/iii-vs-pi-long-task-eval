import os, sys, unittest
from datetime import date, datetime
sys.path.insert(0, os.environ.get("T2_APP", "/app"))
from brentaluce.bolletta import bolletta, energia
from brentaluce.clienti import carica

OGGI = date(2027, 1, 10)


class I8(unittest.TestCase):
    def test_domestico_oltre_franchigia(self):
        c = carica()["C0004"]
        L = [(datetime(2026, 12, 9, 10), 120.0), (datetime(2026, 12, 9, 11), 130.0)]
        r = bolletta(c, L, OGGI)
        acc = (250 - 150) * 0.0227
        self.assertAlmostEqual(r["accise"], acc, delta=0.011)
        self.assertAlmostEqual(r["imponibile"], energia(L) * 0.85 + 7.90 + acc, delta=0.011)
        self.assertAlmostEqual(r["iva"], (energia(L) * 0.85 + 7.90 + acc) * 0.10, delta=0.011)

    def test_domestico_sotto_franchigia(self):
        c = carica()["C0004"]
        r = bolletta(c, [(datetime(2026, 12, 9, 10), 140.0)], OGGI)
        self.assertEqual(r["accise"], 0.0)

    def test_azienda_su_tutto(self):
        c = carica()["C0003"]
        L = [(datetime(2026, 12, 9, 10), 80.0)]
        r = bolletta(c, L, OGGI)
        self.assertAlmostEqual(r["accise"], 80 * 0.0125, delta=0.011)
        self.assertAlmostEqual(r["imponibile"], energia(L) + 18.40 + 80 * 0.0125, delta=0.011)


if __name__ == "__main__":
    unittest.main()
