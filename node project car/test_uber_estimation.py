import json
import unittest
from datetime import datetime
from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

import app
from bolt_estimation import detect_route_fees, estimate_bolt_price
from estimation import estimation


def encode_test_polyline(points):
    encoded = []
    previous_latitude = 0
    previous_longitude = 0
    for latitude, longitude in points:
        latitude = round(latitude * 100_000)
        longitude = round(longitude * 100_000)
        for value in (
            latitude - previous_latitude,
            longitude - previous_longitude,
        ):
            value = ~(value << 1) if value < 0 else value << 1
            while value >= 0x20:
                encoded.append(chr((0x20 | (value & 0x1F)) + 63))
                value >>= 5
            encoded.append(chr(value + 63))
        previous_latitude = latitude
        previous_longitude = longitude
    return "".join(encoded)


class FakeRoutesResponse:
    status_code = 200

    def json(self):
        return {
            "routes": [{
                "duration": "60s",
                "staticDuration": "60s",
                "distanceMeters": 1609,
                "legs": [{
                    "startLocation": {
                        "latLng": {"latitude": 51.5079, "longitude": -0.1246}
                    },
                    "endLocation": {
                        "latLng": {"latitude": 51.5079, "longitude": -0.1246}
                    },
                }],
                "polyline": {
                    "encodedPolyline": encode_test_polyline(
                        [(51.5079, -0.1246)]
                    ),
                },
            }]
        }


class UberEstimationTests(unittest.TestCase):
    def test_journey_form_uses_automatic_bolt_fee_detection(self):
        response = app.app.test_client().get("/")

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(
            b"Bolt route fees are estimated automatically",
            response.data,
        )
        self.assertNotIn(b"bolt_congestion_charge", response.data)
        self.assertNotIn(b"bolt_dartford_toll", response.data)
        self.assertNotIn(b"bolt_airport_fee", response.data)

    def test_existing_model_calculates_central_fare(self):
        estimator = estimation({
            "ride_time": 60,
            "ride_distance": 1609.34,
            "is_central": True,
            "date": "2026-12-07",
            "time": "12:00",
        })

        self.assertAlmostEqual(estimator.calculate_estimation(), 19.56)
        self.assertEqual(estimator.fare_area, "Central London")

    def test_friday_through_sunday_late_night_multiplier_starts_at_22(self):
        test_cases = (
            ("2026-12-11", "21:59", 1.0),
            ("2026-12-11", "22:00", 1.35768),
            ("2026-12-11", "23:00", 1.35768),
            ("2026-12-12", "21:59", 1.2),
            ("2026-12-12", "22:00", 1.35768),
            ("2026-12-13", "22:00", 1.35768),
            ("2026-12-15", "22:00", 1.0),
            ("2026-12-15", "23:00", 1.58),
        )

        for date, time, multiplier in test_cases:
            with self.subTest(date=date, time=time):
                estimator = estimation({
                    "ride_time": 60,
                    "ride_distance": 1609.34,
                    "is_central": True,
                    "date": date,
                    "time": time,
                })
                self.assertAlmostEqual(
                    estimator.calculate_estimation(),
                    19.56 * multiplier,
                )

    def test_friday_late_night_multiplier_matches_updated_user_example(self):
        estimator = estimation({
            "ride_time": 26.5384615385,
            "ride_distance": 5 * 1609.34,
            "is_central": True,
            "date": "2026-12-11",
            "time": "22:00",
        })

        self.assertAlmostEqual(estimator.calculate_estimation(), 26.95, places=2)

    def test_bolt_base_and_busy_estimates_use_supplied_rates(self):
        price = estimate_bolt_price(
            5 * 1609.34,
            19 * 60,
            datetime(2026, 12, 7, 12, 0),
        )
        self.assertAlmostEqual(price, 15.152)

    def test_bolt_friday_to_sunday_late_night_matches_current_quote(self):
        distance_meters = 5 * 1609.34
        duration_seconds = 24.7596153846 * 60

        before_window = estimate_bolt_price(
            distance_meters,
            duration_seconds,
            datetime(2026, 12, 11, 21, 59),
        )
        self.assertAlmostEqual(before_window, 19.62)

        for departure_datetime in (
            datetime(2026, 12, 11, 22, 0),
            datetime(2026, 12, 12, 22, 0),
            datetime(2026, 12, 13, 22, 0),
        ):
            with self.subTest(departure_datetime=departure_datetime):
                price = estimate_bolt_price(
                    distance_meters,
                    duration_seconds,
                    departure_datetime,
                )
                self.assertAlmostEqual(price, 17.89, places=2)

    def test_bolt_peak_windows_apply_twenty_percent_and_respect_boundaries(self):
        test_cases = (
            (datetime(2026, 12, 7, 7, 0), 1.2),
            (datetime(2026, 12, 7, 9, 0), 1.0),
            (datetime(2026, 12, 7, 17, 0), 1.2),
            (datetime(2026, 12, 11, 19, 0), 1.2),
            (datetime(2026, 12, 12, 3, 59), 1.2),
            (datetime(2026, 12, 12, 4, 0), 1.0),
            (datetime(2026, 12, 12, 20, 0), 1.2),
            (datetime(2026, 12, 13, 3, 59), 1.2),
            (datetime(2026, 12, 13, 4, 0), 1.0),
            (datetime(2026, 12, 13, 17, 0), 1.2),
            (datetime(2026, 12, 13, 20, 0), 1.0),
        )

        for departure_datetime, multiplier in test_cases:
            with self.subTest(departure_datetime=departure_datetime):
                price = estimate_bolt_price(
                    5 * 1609.34,
                    19 * 60,
                    departure_datetime,
                )
                self.assertAlmostEqual(price, 9.47 * multiplier * 1.6)

    def test_route_fee_detection_uses_route_and_airport_destination(self):
        fees = detect_route_fees(
            encode_test_polyline([
                (51.4645, 0.2525),
                (51.5079, -0.1246),
                (51.4700, -0.4543),
            ]),
            {"latitude": 51.4700, "longitude": -0.4543},
            "Terminal 5",
        )

        self.assertTrue(fees["congestion_charge"])
        self.assertTrue(fees["dartford_toll"])
        self.assertEqual(fees["airport_fee"], 5.0)

    def test_route_fee_detection_returns_no_fees_for_route_outside_areas(self):
        fees = detect_route_fees(
            encode_test_polyline([
                (51.65, -0.5),
                (51.66, -0.52),
            ]),
            {"latitude": 51.66, "longitude": -0.52},
            "Residential address",
        )

        self.assertFalse(fees["congestion_charge"])
        self.assertFalse(fees["dartford_toll"])
        self.assertEqual(fees["airport_fee"], 0.0)

    def test_uber_deep_link_prefills_route_and_client_id(self):
        route_info = {
            "origin_coordinates": {"latitude": 51.5, "longitude": -0.12},
            "destination_coordinates": {"latitude": 51.6, "longitude": -0.2},
        }
        with patch.object(app, "UBER_CLIENT_ID", "test-client"):
            link = app.build_uber_deep_link(
                "Pickup & station",
                "Dropoff",
                route_info,
            )

        parsed_link = urlparse(link)
        params = parse_qs(parsed_link.query)
        self.assertEqual(parsed_link.scheme, "https")
        self.assertEqual(parsed_link.netloc, "m.uber.com")
        self.assertEqual(parsed_link.path, "/looking")
        self.assertEqual(params["client_id"], ["test-client"])
        self.assertEqual(
            json.loads(params["pickup"][0]),
            {
                "latitude": 51.5,
                "longitude": -0.12,
                "addressLine1": "Pickup & station",
            },
        )
        self.assertEqual(
            json.loads(params["drop[0]"][0]),
            {
                "latitude": 51.6,
                "longitude": -0.2,
                "addressLine1": "Dropoff",
            },
        )

    def test_comparison_route_displays_all_estimates_and_provider_links(self):
        client = app.app.test_client()
        with (
            patch.object(app, "datetime") as app_datetime,
            patch.object(app, "API_KEY", "test-key"),
            patch.object(
                app.requests,
                "post",
                return_value=FakeRoutesResponse(),
            ),
        ):
            app_datetime.now.return_value = datetime(2026, 12, 7, 12, 0)
            response = client.post(
                "/compare",
                data={
                    "pickup": "Pickup",
                    "dropoff": "Dropoff",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"<h3>Black Cab</h3>", response.data)
        self.assertIn(b"/static/freenow-logo.png", response.data)
        self.assertIn(b"Visit FREENOW to book a black cab", response.data)
        self.assertIn(b"https://www.free-now.com/uk/", response.data)
        self.assertIn(b"<h3>Uber</h3>", response.data)
        self.assertIn(b"/static/uber-logo.png", response.data)
        self.assertIn(b"Choose Uber for this trip", response.data)
        self.assertIn(b"<h3>Bolt</h3>", response.data)
        self.assertIn(b"/static/bolt-logo.png", response.data)
        self.assertIn(b"Open Bolt rides and app options", response.data)
        self.assertIn("£11.89".encode(), response.data)
        self.assertIn("£7.40".encode(), response.data)
        self.assertIn("£9.20".encode(), response.data)
        self.assertNotIn(b"Standard estimate", response.data)
        self.assertNotIn(b"Busy-time estimate", response.data)
        self.assertNotIn(b"Day and time adjustments follow", response.data)
        self.assertNotIn(b"Automatically detected route fees", response.data)
        self.assertNotIn(b"Route-based fee detection", response.data)
        self.assertNotIn(b"VAT-inclusive", response.data)


if __name__ == "__main__":
    unittest.main()
