import unittest
from datetime import datetime

from black_cab_estimation import calculate_black_cab_fare


class BlackCabFareTests(unittest.TestCase):
    def test_minimum_fare_applies_to_zero_length_journey(self):
        fare = calculate_black_cab_fare(0, 0, datetime(2026, 12, 7, 10, 0))
        self.assertEqual(fare, 380)

    def test_tariff_one_distance_unit_adds_twenty_pence(self):
        fare = calculate_black_cab_fare(
            85.2, 18.3, datetime(2026, 12, 7, 10, 0)
        )
        self.assertEqual(fare, 400)

    def test_tariff_changes_at_8pm_on_weekday(self):
        fare = calculate_black_cab_fare(
            150, 30, datetime(2026, 12, 7, 19, 59, 50)
        )
        self.assertEqual(fare, 420)

    def test_partial_meter_unit_does_not_increase_fare(self):
        fare = calculate_black_cab_fare(
            42.6, 9.15, datetime(2026, 12, 7, 10, 0)
        )
        self.assertEqual(fare, 380)

    def test_tariff_four_is_applied_after_six_miles(self):
        distance = 6 * 1609.344 + 70.4
        duration = distance / 5
        fare = calculate_black_cab_fare(
            distance, duration, datetime(2026, 12, 7, 10, 0)
        )
        fare_before_tariff_four = calculate_black_cab_fare(
            6 * 1609.344,
            duration * (6 * 1609.344 / distance),
            datetime(2026, 12, 7, 10, 0),
        )
        self.assertEqual(fare, fare_before_tariff_four + 20)

    def test_rejects_negative_distance(self):
        with self.assertRaises(ValueError):
            calculate_black_cab_fare(-1, 60, datetime(2026, 12, 7, 10, 0))


if __name__ == "__main__":
    unittest.main()
