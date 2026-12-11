from datetime import datetime, time
from math import asin, cos, isfinite, radians, sin, sqrt

METRES_PER_MILE = 1609.34
BASE_FARE = 1.00
BOOKING_FEE = 0.50
COST_PER_MILE = 1.10
COST_PER_MINUTE = 0.13
MINIMUM_FARE = 4.50
HIGH_ESTIMATE_MULTIPLIER = 1.6
WEEKEND_LATE_NIGHT_MULTIPLIER = 0.911825
EARTH_RADIUS_METERS = 6_371_000
CENTRAL_LONDON_CENTER = (51.5079, -0.1246)
CENTRAL_LONDON_RADIUS_METERS = 2 * 1609.34
DARTFORD_CROSSING = (51.4645, 0.2525)
DARTFORD_CROSSING_RADIUS_METERS = 300
AIRPORT_RADIUS_METERS = 3_000
LONDON_AIRPORTS = {
    "heathrow": (51.4700, -0.4543),
    "gatwick": (51.1537, -0.1821),
    "stansted": (51.8860, 0.2389),
    "luton": (51.8747, -0.3683),
    "london city": (51.5053, 0.0553),
    "southend": (51.5714, 0.6958),
}


def _is_peak_time(departure_datetime: datetime) -> bool:
    weekday = departure_datetime.weekday()
    departure_time = departure_datetime.time()

    weekday_rush = weekday < 5 and (
        time(7, 0) <= departure_time < time(9, 0)
        or time(17, 0) <= departure_time < time(20, 0)
    )
    friday_or_saturday_night = (
        (weekday == 4 and departure_time >= time(19, 0))
        or (
            weekday == 5
            and (
                departure_time < time(4, 0)
                or departure_time >= time(19, 0)
            )
        )
        or (weekday == 6 and departure_time < time(4, 0))
    )
    sunday_evening = (
        weekday == 6
        and time(17, 0) <= departure_time < time(20, 0)
    )
    return weekday_rush or friday_or_saturday_night or sunday_evening


def decode_route_polyline(encoded: str) -> list[tuple[float, float]]:
    if not isinstance(encoded, str) or not encoded:
        raise ValueError("Google Routes did not include route geometry.")

    coordinates = []
    index = 0
    latitude = 0
    longitude = 0
    while index < len(encoded):
        deltas = []
        for _ in range(2):
            result = 0
            shift = 0
            while True:
                if index >= len(encoded):
                    raise ValueError("Google Routes returned an invalid polyline.")
                value = ord(encoded[index]) - 63
                index += 1
                if value < 0 or value > 63:
                    raise ValueError("Google Routes returned an invalid polyline.")
                result |= (value & 0x1F) << shift
                shift += 5
                if value < 0x20:
                    break
            delta = ~(result >> 1) if result & 1 else result >> 1
            deltas.append(delta)
        latitude += deltas[0]
        longitude += deltas[1]
        coordinates.append((latitude / 100_000, longitude / 100_000))

    return coordinates


def _distance_meters(first: tuple[float, float], second: tuple[float, float]) -> float:
    latitude1, longitude1 = map(radians, first)
    latitude2, longitude2 = map(radians, second)
    latitude_delta = latitude2 - latitude1
    longitude_delta = longitude2 - longitude1
    haversine = (
        sin(latitude_delta / 2) ** 2
        + cos(latitude1) * cos(latitude2) * sin(longitude_delta / 2) ** 2
    )
    return 2 * EARTH_RADIUS_METERS * asin(sqrt(min(1, haversine)))


def _distance_to_route_meters(
    point: tuple[float, float],
    route: list[tuple[float, float]],
) -> float:
    if len(route) == 1:
        return _distance_meters(point, route[0])

    reference_latitude = radians(point[0])
    scale_x = EARTH_RADIUS_METERS * cos(reference_latitude)
    scale_y = EARTH_RADIUS_METERS

    def project(coordinates):
        latitude, longitude = coordinates
        return scale_x * radians(longitude), scale_y * radians(latitude)

    point_x, point_y = project(point)
    minimum_distance = float("inf")
    for start, end in zip(route, route[1:]):
        start_x, start_y = project(start)
        end_x, end_y = project(end)
        delta_x = end_x - start_x
        delta_y = end_y - start_y
        segment_length_squared = delta_x * delta_x + delta_y * delta_y
        if segment_length_squared == 0:
            fraction = 0.0
        else:
            fraction = max(
                0.0,
                min(
                    1.0,
                    (
                        (point_x - start_x) * delta_x
                        + (point_y - start_y) * delta_y
                    ) / segment_length_squared,
                ),
            )
        closest_x = start_x + fraction * delta_x
        closest_y = start_y + fraction * delta_y
        distance = sqrt(
            (point_x - closest_x) ** 2 + (point_y - closest_y) ** 2
        )
        minimum_distance = min(minimum_distance, distance)
    return minimum_distance


def detect_route_fees(
    encoded_route: str,
    destination_coordinates: dict[str, float],
    dropoff: str,
) -> dict[str, bool | float]:
    route = decode_route_polyline(encoded_route)
    congestion_charge = (
        _distance_to_route_meters(CENTRAL_LONDON_CENTER, route)
        <= CENTRAL_LONDON_RADIUS_METERS
    )
    dartford_toll = (
        _distance_to_route_meters(DARTFORD_CROSSING, route)
        <= DARTFORD_CROSSING_RADIUS_METERS
    )

    airport_destination = "airport" in dropoff.casefold()
    try:
        destination = (
            float(destination_coordinates["latitude"]),
            float(destination_coordinates["longitude"]),
        )
    except (KeyError, TypeError, ValueError):
        destination = None
    if destination is not None:
        airport_destination = airport_destination or any(
            _distance_meters(destination, airport_coordinates)
            <= AIRPORT_RADIUS_METERS
            for airport_coordinates in LONDON_AIRPORTS.values()
        )

    return {
        "congestion_charge": congestion_charge,
        "dartford_toll": dartford_toll,
        "airport_fee": 5.0 if airport_destination else 0.0,
    }


def estimate_bolt_price(
    distance_meters: float,
    duration_seconds: float,
    departure_datetime: datetime,
    congestion_charge: bool = False,
    dartford_toll: bool = False,
    airport_fee: float = 0.0,
) -> float:
    if not isfinite(distance_meters) or distance_meters < 0:
        raise ValueError("Distance must be a finite, non-negative number of metres.")
    if not isfinite(duration_seconds) or duration_seconds < 0:
        raise ValueError("Duration must be a finite, non-negative number of seconds.")
    if departure_datetime.tzinfo is not None:
        raise ValueError("Departure time must be local and timezone-naive.")
    if not isfinite(airport_fee) or airport_fee < 0:
        raise ValueError("Airport fee must be a finite, non-negative amount.")

    ride_fare = max(
        MINIMUM_FARE,
        BASE_FARE
        + BOOKING_FEE
        + COST_PER_MILE * (distance_meters / METRES_PER_MILE)
        + COST_PER_MINUTE * (duration_seconds / 60),
    )

    weekend_late_night = (
        departure_datetime.weekday() in (4, 5, 6)
        and departure_datetime.time() >= time(22, 0)
    )
    day_time_multiplier = (
        1.2
        if _is_peak_time(departure_datetime) or weekend_late_night
        else 1.0
    )

    fees = (
        (2.00 if congestion_charge else 0.0)
        + (2.50 if dartford_toll else 0.0)
        + airport_fee
    )
    estimate = (
        ride_fare
        * day_time_multiplier
        * HIGH_ESTIMATE_MULTIPLIER
        + fees
    )
    if weekend_late_night:
        estimate *= WEEKEND_LATE_NIGHT_MULTIPLIER
    return estimate
