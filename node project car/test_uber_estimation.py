import json
import unittest
from datetime import datetime
from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

import app
from estimation import estimation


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
            }]
        }


class UberEstimationTests(unittest.TestCase):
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

    def test_comparison_route_displays_both_estimates(self):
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
                data={"pickup": "Pickup", "dropoff": "Dropoff"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Black cab", response.data)
        self.assertIn(b"Visit FREENOW to book a black cab", response.data)
        self.assertIn(b"https://www.free-now.com/uk/", response.data)
        self.assertIn(b"Uber", response.data)
        self.assertIn(b"Choose Uber for this trip", response.data)
        self.assertIn("£11.89".encode(), response.data)
        self.assertIn("£7.40".encode(), response.data)


if __name__ == "__main__":
    unittest.main()
