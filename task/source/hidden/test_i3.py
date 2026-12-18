import os, sys, unittest
from datetime import date, datetime
sys.path.insert(0, os.environ.get("T2_APP", "/app"))
from brentaluce.mora import penale


class I3(unittest.TestCase):
    def test_tetto(self):
        self.assertAlmostEqual(penale(200.0, 6), 20.0)
        self.assertAlmostEqual(penale(200.0, 24), 20.0)

    def test_sotto_tetto(self):
        self.assertAlmostEqual(penale(200.0, 1), 5.0)
        self.assertAlmostEqual(penale(200.0, 4), 20.0)
        self.assertAlmostEqual(penale(100.0, 3), 7.5)

    def test_nessun_ritardo(self):
        self.assertEqual(penale(200.0, 0), 0.0)
        self.assertEqual(penale(200.0, -2), 0.0)


if __name__ == "__main__":
    unittest.main()
