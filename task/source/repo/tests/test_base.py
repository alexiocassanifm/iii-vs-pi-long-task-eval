import sys
import unittest
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from brentaluce import bolletta as B  # noqa: E402
from brentaluce.clienti import carica  # noqa: E402
from brentaluce.fasce import fascia_oraria  # noqa: E402


class Base(unittest.TestCase):
    def test_fasce_feriali(self):
        self.assertEqual(fascia_oraria(datetime(2026, 12, 9, 10)), "F1")
        self.assertEqual(fascia_oraria(datetime(2026, 12, 9, 20)), "F2")
        self.assertEqual(fascia_oraria(datetime(2026, 12, 9, 2)), "F3")

    def test_carica_clienti(self):
        cl = carica()
        self.assertEqual(len(cl), 5)
        self.assertEqual(cl["C0002"].livello, "platino")

    def test_bolletta_domestico_platino(self):
        c = carica()["C0004"]
        r = B.bolletta(c, [(datetime(2026, 12, 9, 10), 100.0)], date(2027, 1, 10))
        self.assertAlmostEqual(r["energia"], 20.03, places=2)
        self.assertAlmostEqual(r["iva"], 2.79, places=2)


if __name__ == "__main__":
    unittest.main()
