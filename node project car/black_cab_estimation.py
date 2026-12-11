from datetime import datetime, time, timedelta
from math import floor, isfinite

SIX_MILES_METERS = 6 * 1609.344
FARE_UNIT_PENCE = 20
MINIMUM_FARE_PENCE = 380
SPEED_THRESHOLD_MPH = 10.4

TARIFF_RATES = {
    1: {"distance_meters": 85.2, "time_seconds": 18.3},
    2: {"distance_meters": 70.4, "time_seconds": 15.1},
    3: {"distance_meters": 66.5, "time_seconds": 14.3},
    4: {"distance_meters": 70.4, "time_seconds": 15.1},
}


def _tariff_at(moment: datetime) -> int:
    weekday = moment.weekday()
    current_time = moment.time()
    if current_time < time(5) or current_time >= time(22):
        return 3
    if current_time >= time(20):
        return 2
    if weekday >= 5:
        return 2
    return 1


def _next_tariff_boundary(moment: datetime) -> datetime:
    boundaries = []
    for day_offset in (0, 1):
        date = moment.date() + timedelta(days=day_offset)
        for hour in (5, 20, 22):
            boundary = datetime.combine(date, time(hour))
            if boundary > moment:
                boundaries.append(boundary)
    return min(boundaries)


def calculate_black_cab_fare(
    distance_meters: float,
    duration_seconds: float,
    departure_datetime: datetime,
) -> int:
    """Return an estimated meter fare in pence using the supplied tariff table.

    The route's average speed is used to choose distance or time charging,
    since Google Routes provides total distance and duration rather than speeds
    for individual parts of the journey.
    """
    if not isfinite(distance_meters) or distance_meters < 0:
        raise ValueError("Distance must be a finite, non-negative number of metres.")
    if not isfinite(duration_seconds) or duration_seconds < 0:
        raise ValueError("Duration must be a finite, non-negative number of seconds.")
    if departure_datetime.tzinfo is not None:
        raise ValueError("Departure time must be local and timezone-naive.")
    if duration_seconds == 0:
        speed_mph = float("inf") if distance_meters else 0
    else:
        speed_mph = distance_meters / duration_seconds * 2.2369362920544
    use_time_rate = speed_mph < SPEED_THRESHOLD_MPH

    meter_units = 0.0
    if duration_seconds == 0:
        tariff = _tariff_at(departure_datetime)
        first_leg = min(distance_meters, SIX_MILES_METERS)
        meter_units += first_leg / TARIFF_RATES[tariff]["distance_meters"]
        if distance_meters > SIX_MILES_METERS:
            meter_units += (
                distance_meters - SIX_MILES_METERS
            ) / TARIFF_RATES[4]["distance_meters"]
    else:
        elapsed_seconds = 0.0
        distance_travelled = 0.0
        speed_meters_per_second = distance_meters / duration_seconds

        while elapsed_seconds < duration_seconds:
            current_time = departure_datetime + timedelta(seconds=elapsed_seconds)
            is_over_six_miles = distance_travelled >= SIX_MILES_METERS
            tariff = (
                4
                if is_over_six_miles
                else _tariff_at(current_time)
            )
            seconds_to_boundary = (
                _next_tariff_boundary(current_time) - current_time
            ).total_seconds()
            segment_seconds = min(
                duration_seconds - elapsed_seconds,
                seconds_to_boundary,
            )

            if not is_over_six_miles and speed_meters_per_second > 0:
                seconds_to_six_miles = (
                    SIX_MILES_METERS - distance_travelled
                ) / speed_meters_per_second
                segment_seconds = min(segment_seconds, seconds_to_six_miles)

            rate = TARIFF_RATES[tariff]
            if use_time_rate:
                meter_units += segment_seconds / rate["time_seconds"]
            else:
                meter_units += (
                    segment_seconds * speed_meters_per_second
                ) / rate["distance_meters"]

            elapsed_seconds += segment_seconds
            distance_travelled += segment_seconds * speed_meters_per_second

    fare_increments = floor(meter_units + 1e-12)
    return MINIMUM_FARE_PENCE + fare_increments * FARE_UNIT_PENCE
