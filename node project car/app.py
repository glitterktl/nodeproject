import os
from pathlib import Path
from flask import Flask, request, render_template_string, jsonify
import requests
from estimation import estimation

API_KEY = os.environ.get("GOOGLE_ROUTES_KEY")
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
    #gets called third by prpare route
    pickup = form.get("pickup", "").strip()
    dropoff = form.get("dropoff", "").strip()
    origin = {"address": add_london_context(pickup)}
    destination = {"address": add_london_context(dropoff)}
    travel_mode = "DRIVE"
    routing_preference = "TRAFFIC_AWARE"

    print(f"origin: {origin}")
    print(f"destination: {destination}")
    print(f"travel_mode: {travel_mode}")
    print(f"routing_preference: {routing_preference}")

    return {
        "origin": origin,
        "destination": destination,
        "travelMode": travel_mode,
        "routingPreference": routing_preference,
    }


def parse_route_info(route_data):
    routes = route_data.get("routes", [])
    if not routes:
        return None

    route = routes[0]
    legs = route.get("legs", [])
    if not legs:
        raise ValueError("Route response did not include leg locations.")

    seconds = float(route["duration"].removesuffix("s"))
    static_seconds = float(route["staticDuration"].removesuffix("s"))
    if static_seconds <= 0:
        raise ValueError("Route static duration must be greater than zero.")
    meters = int(route["distanceMeters"])
    ride_time = str(round(seconds / 60, 1))
    ride_distance = str(meters)
    traffic = f"{seconds / static_seconds:.2f}"
    print(f"ride_time: {ride_time}")
    print(f"ride_distance: {ride_distance}")
    print(f"traffic: {traffic}")
    return {
        "ride_time": ride_time,
        "ride_time_mins": ride_time,
        "ride_distance": ride_distance,
        "traffic": traffic,
        "origin_coordinates": legs[0]["startLocation"]["latLng"],
        "destination_coordinates": legs[-1]["endLocation"]["latLng"],
    }


####################################################################
@app.route('/', methods=['GET'])
def index():
    #first one yh
    return render_template_string(
        index_file.read_text(encoding="utf-8"),
        message="",
    )
#####################################################################
@app.route('/prepare_route', methods=['POST'])
#second one
def prepare_route():
    print(4)
    route_json = form_to_json(request.form)
    if not route_json["origin"]["address"] or not route_json["destination"]["address"]:
        return render_template_string(
            index_file.read_text(encoding="utf-8"),
            pickup=route_json["origin"]["address"],
            dropoff=route_json["destination"]["address"],
            message="Please enter both a pickup and a dropoff location.",
        ), 400

    return send_to_routesapi(route_json)
#########################################################################
@app.route('/estimate_price', methods=['POST'])
def estimate_price():
    print(5)
    data = request.get_json()
    if not isinstance(data, dict):
        return jsonify({"error": "A route estimate request is required."}), 400

    try:
        estimator = estimation(data)
        estimated_price = estimator.calculate_estimation()
    except (KeyError, TypeError, ValueError) as error:
        return jsonify({"error": str(error)}), 400

    return jsonify({"estimated_price": estimated_price})
##################################################################################

@app.route('/send_to_routesapi', methods=['POST'])
def send_to_routesapi(route_json=None):
    if route_json is None:
        route_json = form_to_json(request.form)

    pickup = route_json["origin"]["address"]
    dropoff = route_json["destination"]["address"]
    if not API_KEY:
        return render_template_string(
            index_file.read_text(encoding="utf-8"),
            pickup=pickup,
            dropoff=dropoff,
            message="Route lookup is unavailable because the API key is not configured.",
        ), 503

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": API_KEY,
        "X-Goog-FieldMask": (
            "routes.duration,routes.staticDuration,routes.distanceMeters,"
            "routes.legs.startLocation.latLng,routes.legs.endLocation.latLng"
        ),
    }

    try:
        response = requests.post(URL, headers=headers, json=route_json, timeout=10)
    except requests.RequestException:
        app.logger.exception("Google Routes request failed")
        return render_template_string(
            index_file.read_text(encoding="utf-8"),
            pickup=pickup,
            dropoff=dropoff,
            message="Could not contact Google Routes. Please try again.",
        ), 502

    if response.status_code == 200:
        try:
            route_data = response.json()
            route_info = parse_route_info(route_data)
        except (KeyError, TypeError, ValueError):
            app.logger.exception("Google Routes returned an invalid response")
            return render_template_string(
                index_file.read_text(encoding="utf-8"),
                pickup=pickup,
                dropoff=dropoff,
                message="Google Routes returned an invalid response.",
            ), 502

        if route_info is None:
            return render_template_string(
                index_file.read_text(encoding="utf-8"),
                pickup=pickup,
                dropoff=dropoff,
                message="No route was found for those locations. Check the names and try again.",
            ), 404

        app.logger.info(
            "Google Routes returned %s minutes and %s meters",
            route_info["ride_time_mins"],
            route_info["ride_distance"],
        )

        try:
            estimator = estimation(route_info)
            estimated_price = estimator.calculate_estimation()
        except (KeyError, TypeError, ValueError):
            app.logger.exception("Could not estimate the route price")
            return render_template_string(
                index_file.read_text(encoding="utf-8"),
                pickup=pickup,
                dropoff=dropoff,
                message="A route was found, but its price could not be estimated.",
            ), 502

        return render_template_string(
            result_file.read_text(encoding="utf-8"),
            pickup=pickup,
            dropoff=dropoff,
            ride_time_mins=route_info["ride_time_mins"],
            ride_distance_miles=estimator.ride_distance,
            estimated_price=estimated_price,
            fare_area=estimator.fare_area,
        )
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
        return render_template_string(
            index_file.read_text(encoding="utf-8"),
            pickup=pickup,
            dropoff=dropoff,
            message=message,
        ), status
    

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