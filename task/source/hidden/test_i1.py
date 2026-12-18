import os, sys, unittest
from datetime import date, datetime
sys.path.insert(0, os.environ.get("T2_APP", "/app"))
from brentaluce.fasce import fascia_oraria


class I1(unittest.TestCase):
    def test_domenica_f3(self):
        for h in (0, 7, 10, 15, 22, 23):
            self.assertEqual(fascia_oraria(datetime(2026, 12, 13, h)), "F3", h)

    def test_sabato_invariato(self):
        self.assertEqual(fascia_oraria(datetime(2026, 12, 12, 10)), "F2")
        self.assertEqual(fascia_oraria(datetime(2026, 12, 12, 23)), "F3")
        self.assertEqual(fascia_oraria(datetime(2026, 12, 12, 6)), "F3")

    def test_feriali_invariati(self):
        self.assertEqual(fascia_oraria(datetime(2026, 12, 11, 8)), "F1")
        self.assertEqual(fascia_oraria(datetime(2026, 12, 11, 7)), "F2")
        self.assertEqual(fascia_oraria(datetime(2026, 12, 11, 19)), "F2")


if __name__ == "__main__":
    unittest.main()
