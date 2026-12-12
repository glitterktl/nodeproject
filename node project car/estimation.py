from datetime import date, datetime, time
from math import asin, cos, radians, sin, sqrt
from zoneinfo import ZoneInfo

METRES_PER_MILE = 1609.34
MIN_FARE = 4.30
CENTRAL_BASE_FARE = 8.60
CENTRAL_COST_PER_MILE = 1.16
CENTRAL_COST_PER_MINUTE = 0.13
CENTRAL_EXTRAS = 2.00
OUTER_BASE_FARE = 8.47
OUTER_COST_PER_MILE = 1.01
OUTER_COST_PER_MINUTE = 0.11
OUTER_EXTRAS = 0.00
CENTRAL_RADIUS_MILES = 2.0
CHARING_CROSS = (51.5079, -0.1246)
EARTH_RADIUS_MILES = 3958.7613
LATE_NIGHT_FARE_MULTIPLIER = 1.58
WEEKEND_LATE_NIGHT_FARE_MULTIPLIER = 1.35768


def estimate_price(
    distance_m,
    duration_s,
    base,
    per_mile,
    per_min,
    extras=0.0,
    min_fare=0.0,
):
    miles = distance_m / METRES_PER_MILE
    minutes = duration_s / 60

    price = base + per_mile * miles + per_min * minutes + extras
    return max(price, min_fare)


def distance_from_charing_cross_miles(latitude, longitude):
    center_lat, center_lon = CHARING_CROSS
    latitude_radians = radians(latitude)
    center_lat_radians = radians(center_lat)
    latitude_delta = radians(latitude - center_lat)
    longitude_delta = radians(longitude - center_lon)

    haversine = (
        sin(latitude_delta / 2) ** 2
        + cos(center_lat_radians)
        * cos(latitude_radians)
        * sin(longitude_delta / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * asin(sqrt(min(1.0, haversine)))


def route_is_central(origin_coordinates, destination_coordinates):
    return all(
        distance_from_charing_cross_miles(
            float(coordinates["latitude"]),
            float(coordinates["longitude"]),
        ) <= CENTRAL_RADIUS_MILES
        for coordinates in (origin_coordinates, destination_coordinates)
    )


class estimation:
    def __init__(self, data):
        print("Estimation class instantiated")
        self.data = data

        duration = data.get("duration", data.get("ride_time", data.get("ride_time_mins")))
        if duration is None:
            raise ValueError("A ride duration in minutes is required.")
        if isinstance(duration, str) and duration.endswith("s"):
            self.duration_s = float(duration[:-1])
        else:
            self.duration_s = float(duration) * 60
        self.ride_time = self.duration_s / 60
        print(self.ride_time)

        if "distance" in data:
            self.distance_m = float(data["distance"]) * METRES_PER_MILE
        elif "ride_distance" in data:
            self.distance_m = float(data["ride_distance"])
        else:
            raise ValueError("A ride distance is required.")
        self.ride_distance = self.distance_m / METRES_PER_MILE
        print(self.ride_distance)

        origin_coordinates = data.get("origin_coordinates")
        destination_coordinates = data.get("destination_coordinates")
        if origin_coordinates is not None and destination_coordinates is not None:
            self.is_central = route_is_central(
                origin_coordinates,
                destination_coordinates,
            )
        elif isinstance(data.get("is_central"), bool):
            self.is_central = data["is_central"]
        else:
            raise ValueError(
                "Route coordinates or an is_central value are required "
                "to select the fare area."
            )
        self.fare_area = "Central London" if self.is_central else "Outer London"

        self.traffic = float(data.get("traffic", 1))
        self.isitrain = data.get("isitrain", False)
        self.availability = float(data.get("availability", 1))
        print(self.traffic)

        raw_date = data.get("date")
        raw_time = data.get("time")
        now_london = datetime.now(ZoneInfo("Europe/London"))
        self.date = date.fromisoformat(raw_date) if raw_date else now_london.date()
        self.time = time.fromisoformat(raw_time) if raw_time else now_london.time()

    def calculate_estimation(self):
        if self.is_central:
            base_fare = CENTRAL_BASE_FARE
            cost_per_mile = CENTRAL_COST_PER_MILE
            cost_per_minute = CENTRAL_COST_PER_MINUTE
            extras = CENTRAL_EXTRAS
        else:
            base_fare = OUTER_BASE_FARE
            cost_per_mile = OUTER_COST_PER_MILE
            cost_per_minute = OUTER_COST_PER_MINUTE
            extras = OUTER_EXTRAS

        estimate = estimate_price(
            distance_m=self.distance_m,
            duration_s=self.duration_s,
            base=base_fare,
            per_mile=cost_per_mile,
            per_min=cost_per_minute,
            extras=extras,
            min_fare=MIN_FARE,
        )

        weekday = self.date.weekday()
        weekend_late_night = weekday in (4, 5, 6) and self.time >= time(22, 0)
        if weekend_late_night:
            estimate *= WEEKEND_LATE_NIGHT_FARE_MULTIPLIER
        elif weekday in (5, 6):
            estimate *= 1.2
        elif time(7, 0) <= self.time < time(11, 0):
            if weekday in (0, 4):
                estimate *= 1.2
            elif weekday in (1, 2, 3):
                estimate *= 1.1

        

        if self.traffic > 1:
            estimate *= self.traffic

        if self.time >= time(23, 0) and not weekend_late_night:
            estimate *= LATE_NIGHT_FARE_MULTIPLIER

        return max(estimate, MIN_FARE)
    
