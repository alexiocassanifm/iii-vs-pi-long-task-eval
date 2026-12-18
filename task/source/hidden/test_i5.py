import os, sys, unittest
from datetime import date, datetime
sys.path.insert(0, os.environ.get("T2_APP", "/app"))
from brentaluce.importi import euro


class I5(unittest.TestCase):
    def test_meta_per_eccesso(self):
        self.assertEqual(euro(0.125), 0.13)
        self.assertEqual(euro(2.675), 2.68)
        self.assertEqual(euro(1.005), 1.01)

    def test_negativi(self):
        self.assertEqual(euro(-0.125), -0.13)

    def test_normali_e_tipo(self):
        self.assertEqual(euro(10.0), 10.0)
        self.assertEqual(euro(3.14159), 3.14)
        self.assertIsInstance(euro(1.5), float)


if __name__ == "__main__":
    unittest.main()
