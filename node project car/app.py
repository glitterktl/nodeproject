import os
import json
from pathlib import Path
from datetime import datetime
from math import isfinite
from urllib.parse import urlencode
from flask import Flask, request, render_template_string, jsonify
import requests
from bolt_estimation import detect_route_fees, estimate_bolt_price
from black_cab_estimation import calculate_black_cab_fare
from estimation import estimation

API_KEY = os.environ.get("GOOGLE_ROUTES_KEY")
UBER_CLIENT_ID = os.environ.get("UBER_CLIENT_ID")
URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
LONDON_CONTEXT = "London, UK"

app = Flask(__name__)
index_file = Path(__file__).resolve().parent.parent / "index.html"
result_file = Path(__file__).resolve().parent / "route_result.html"
###################################################################


def add_london_context(address):
    if address and "london" not in address.casefold():
        return f"{address}, {LONDON_CONTEXT}"
    return address


def form_to_json(form):
    pickup = add_london_context(form.get("pickup", "").strip())
    dropoff = add_london_context(form.get("dropoff", "").strip())
    return {
        "origin": {"address": pickup},
        "destination": {"address": dropoff},
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_AWARE",
    }


def render_index(form=None, message="", status=200):
    form = form or {}
    return render_template_string(
        index_file.read_text(encoding="utf-8"),
        pickup=form.get("pickup", ""),
        dropoff=form.get("dropoff", ""),
        message=message,
        black_cab_fare_pence=None,
    ), status


def parse_route_info(route_data):
    if not isinstance(route_data, dict):
        raise ValueError("Route response must be an object.")
    routes = route_data.get("routes", [])
    if not routes:
        return None

    route = routes[0]
    legs = route.get("legs", [])
    if not legs:
        raise ValueError("Route response did not include leg locations.")

    seconds = float(str(route["duration"]).removesuffix("s"))
    static_seconds = float(str(route.get("staticDuration", "0s")).removesuffix("s"))
    meters = int(route["distanceMeters"])
    if (
        not isfinite(seconds)
        or seconds < 0
        or not isfinite(static_seconds)
        or static_seconds < 0
        or meters < 0
    ):
        raise ValueError("Route duration and distance must be non-negative.")
    return {
        "ride_time_mins": round(seconds / 60, 1),
        "ride_time_seconds": seconds,
        "ride_distance": meters,
        "traffic": seconds / static_seconds if static_seconds else 1,
        "origin_coordinates": legs[0]["startLocation"]["latLng"],
        "destination_coordinates": legs[-1]["endLocation"]["latLng"],
        "route_polyline": route["polyline"]["encodedPolyline"],
    }
    if UBER_CLIENT_ID:
        params["client_id"] = UBER_CLIENT_ID

    return f"https://m.uber.com/looking?{urlencode(params)}"

    if "staticDuration" in route:
        static_seconds = float(route["staticDuration"].removesuffix("s"))
        if not isfinite(static_seconds) or static_seconds < 0:
            raise ValueError("Route static duration must be non-negative.")
        route_info["traffic"] = seconds / static_seconds if static_seconds else 1

    legs = route.get("legs", [])
    if legs:
        route_info["origin_coordinates"] = legs[0]["startLocation"]["latLng"]
        route_info["destination_coordinates"] = legs[-1]["endLocation"]["latLng"]

    return route_info


def build_uber_deep_link(pickup, dropoff, route_info):
    pickup_location = route_info.get("origin_coordinates")
    dropoff_location = route_info.get("destination_coordinates")
    if not pickup_location or not dropoff_location:
        return None
    try:
        pickup_coords = {
            "latitude": float(pickup_location["latitude"]),
            "longitude": float(pickup_location["longitude"]),
        }
        dropoff_coords = {
            "latitude": float(dropoff_location["latitude"]),
            "longitude": float(dropoff_location["longitude"]),
        }
    except (KeyError, TypeError, ValueError):
        return None

    params = {
        "pickup": json.dumps({
            **pickup_coords,
            "addressLine1": pickup,
        }, separators=(",", ":")),
        "drop[0]": json.dumps({
            **dropoff_coords,
            "addressLine1": dropoff,
        }, separators=(",", ":")),
    }
    if UBER_CLIENT_ID:
        params["client_id"] = UBER_CLIENT_ID

    return f"https://m.uber.com/looking?{urlencode(params)}"

####################################################################
@app.route('/', methods=['GET'])
def index():
    return render_index()
#####################################################################
@app.route('/compare', methods=['POST'])
@app.route('/prepare_route', methods=['POST'])
def prepare_route():
    route_json = form_to_json(request.form)
    departure_datetime = datetime.now()

    if not route_json["origin"]["address"] or not route_json["destination"]["address"]:
        return render_index(
            request.form,
            "Please enter both a pickup and a dropoff location.",
            400,
        )

    return send_to_routesapi(route_json, departure_datetime)
#########################################################################
@app.route('/estimate_price', methods=['POST'])
def estimate_price():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON request body is required."}), 400

    try:
        estimator = estimation(data)
        estimated_price = estimator.calculate_estimation()
    except (KeyError, TypeError, ValueError) as error:
        return jsonify({"error": str(error)}), 400

    return jsonify({
        "estimated_price": estimated_price,
        "fare_area": estimator.fare_area,
    })
##################################################################################

@app.route('/send_to_routesapi', methods=['POST'])
def send_to_routesapi(route_json=None, departure_datetime=None):
    if route_json is None:
        route_json = form_to_json(request.form)
    if departure_datetime is None:
        departure_datetime = datetime.now()

    pickup = route_json["origin"]["address"]
    dropoff = route_json["destination"]["address"]
    if not API_KEY:
        return render_index(
            request.form,
            "Route lookup is unavailable because the API key is not configured.",
            503,
        )

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": API_KEY,
        "X-Goog-FieldMask": (
            "routes.duration,routes.staticDuration,routes.distanceMeters,"
            "routes.legs.startLocation.latLng,routes.legs.endLocation.latLng,"
            "routes.polyline.encodedPolyline"
        ),
    }

    try:
        response = requests.post(URL, headers=headers, json=route_json, timeout=10)
    except requests.RequestException:
        app.logger.exception("Google Routes request failed")
        return render_index(
            request.form,
            "Could not contact Google Routes. Please try again.",
            502,
        )

    if response.status_code == 200:
        try:
            route_data = response.json()
            route_info = parse_route_info(route_data)
            if route_info is not None:
                estimator = estimation({
                    "duration": f"{route_info['ride_time_seconds']}s",
                    "ride_distance": route_info["ride_distance"],
                    "traffic": route_info["traffic"],
                    "origin_coordinates": route_info["origin_coordinates"],
                    "destination_coordinates": route_info["destination_coordinates"],
                    "date": departure_datetime.date().isoformat(),
                    "time": departure_datetime.time().isoformat(),
                })
                route_info["fare_area"] = estimator.fare_area
                route_info["uber_estimated_price"] = (
                    estimator.calculate_estimation()
                )
                route_info["black_cab_fare_pence"] = (
                    calculate_black_cab_fare(
                        route_info["ride_distance"],
                        route_info["ride_time_seconds"],
                        departure_datetime,
                    )
                )
                bolt_fees = detect_route_fees(
                    route_info["route_polyline"],
                    route_info["destination_coordinates"],
                    dropoff,
                )
                route_info["bolt_estimated_price"] = estimate_bolt_price(
                    route_info["ride_distance"],
                    route_info["ride_time_seconds"],
                    departure_datetime,
                    **bolt_fees,
                )
        except (KeyError, TypeError, ValueError):
            app.logger.exception("Google Routes returned an invalid response")
            return render_index(
                request.form,
                "Google Routes returned an invalid response.",
                502,
            )

        if route_info is None:
            message = "No route was found for those locations. Check the names and try again."
            return render_index(request.form, message, 404)
        else:
            return render_template_string(
                result_file.read_text(encoding="utf-8"),
                pickup=pickup,
                dropoff=dropoff,
                ride_time_mins=route_info["ride_time_mins"],
                ride_distance_miles=estimator.ride_distance,
                fare_area=route_info["fare_area"],
                uber_estimated_price=route_info["uber_estimated_price"],
                black_cab_fare_pence=route_info["black_cab_fare_pence"],
                uber_url=build_uber_deep_link(pickup, dropoff, route_info),
                bolt_estimated_price=route_info["bolt_estimated_price"],
            ), 200
    else:
        try:
            error_data = response.json().get("error", {})
        except ValueError:
            error_data = {}

        if response.status_code == 404 or error_data.get("status") == "NOT_FOUND":
            message = "No route was found for those locations. Check the names and try again."
            status = 404
        else:
            message = f"Google Routes could not check this trip: {error_data.get('message', 'Please try again later.')}"
            status = 502

        app.logger.error("Google Routes API error %s: %s", response.status_code, response.text)
        return render_index(request.form, message, status)
    

##################################################################

@app.route('/get_route_info', methods=['POST'])
def get_route_info():
    route_data = request.get_json(silent=True)
    if not isinstance(route_data, dict):
        return jsonify({"error": "A Google Routes response is required."}), 400

    try:
        route_info = parse_route_info(route_data)
    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Google Routes returned invalid route details."}), 502

    if route_info is None:
        return jsonify({"error": "No route found"}), 404
    return jsonify(route_info)

if __name__ == '__main__':
    app.run(debug=True, port=5001)