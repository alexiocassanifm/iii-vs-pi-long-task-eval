import os, sys, unittest
from datetime import date, datetime
sys.path.insert(0, os.environ.get("T2_APP", "/app"))
from brentaluce.clienti import Cliente, anni_pieni


def c(d):
    return Cliente("X", "x", "domestico", "oro", d)


class I2(unittest.TestCase):
    def test_prima_dell_anniversario(self):
        self.assertEqual(anni_pieni(c(date(2022, 12, 20)), date(2026, 1, 15)), 3)
        self.assertEqual(anni_pieni(c(date(2022, 12, 20)), date(2026, 12, 19)), 3)

    def test_anniversario_e_dopo(self):
        self.assertEqual(anni_pieni(c(date(2022, 12, 20)), date(2026, 12, 20)), 4)
        self.assertEqual(anni_pieni(c(date(2022, 12, 20)), date(2027, 1, 2)), 4)

    def test_29_febbraio(self):
        self.assertEqual(anni_pieni(c(date(2024, 2, 29)), date(2025, 2, 27)), 0)
        self.assertEqual(anni_pieni(c(date(2024, 2, 29)), date(2025, 2, 28)), 1)
        self.assertEqual(anni_pieni(c(date(2024, 2, 29)), date(2028, 2, 29)), 4)

    def test_prima_dell_inizio(self):
        self.assertEqual(anni_pieni(c(date(2026, 5, 1)), date(2026, 1, 1)), 0)


if __name__ == "__main__":
    unittest.main()
