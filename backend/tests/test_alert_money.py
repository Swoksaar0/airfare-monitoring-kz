from datetime import date, timedelta
from decimal import Decimal
import unittest

from pydantic import ValidationError
from app.schemas import AlertCreate


class AlertMoneyTests(unittest.TestCase):
    def make_alert(self, threshold):
        return AlertCreate(
            device_token="test-device",
            route_id=1,
            departure_date=date.today() + timedelta(days=7),
            threshold_kzt=threshold,
        )

    def test_valid_thresholds_preserve_precision(self):
        for value in ("0.01", "25000.99", "9999999999.99"):
            with self.subTest(value=value):
                result = self.make_alert(value)
                self.assertIsInstance(result.threshold_kzt, Decimal)
                self.assertEqual(result.threshold_kzt, Decimal(value))

    def test_invalid_thresholds_are_rejected(self):
        for value in (
            0, -1, True, None, "NaN", "Infinity",
            "-Infinity", "0.001", "25000.999",
            "10000000000.00", "invalid",
        ):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    self.make_alert(value)


if __name__ == "__main__":
    unittest.main()
