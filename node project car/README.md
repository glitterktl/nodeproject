# RideCompare

RideCompare is a simple page for planning a journey and comparing ride estimates. It currently provides a responsive form for entering a pickup location and destination.

## Features

### Journey input form

The journey form includes:

- Pickup location and destination fields
- A submit button
- Server-side checks that reject missing or whitespace-only locations

The `/prepare_route` endpoint trims both values and returns HTTP 400 if either one is empty.

### Responsive and accessible design

- Adapts to desktop and mobile screen sizes
- Uses visible labels for both location fields
- Includes a clear keyboard focus state for controls
- Honors the visitor's reduced-motion preference
- Uses semantic page sections and an accessible brand link

## Project structure

```text
.
├── index.html  # Page structure and journey form
├── style.css   # Layout, colors, responsiveness, and interactions
└── README.md   # Project documentation
```

## Run locally

1. Open a terminal in the `node project car` folder.
2. Activate the virtual environment with `source .venv/bin/activate`.
3. Install dependencies with `python -m pip install -r requirements.txt`.
4. Start Flask with `python app.py`.
5. Open `http://127.0.0.1:5000` in a browser.

The Flask app serves the `index.html` form from the repository folder above.

## Form submission and validation

Flask's `/prepare_route` endpoint reads the `pickup` and `dropoff` form fields,
trims surrounding whitespace, and adds London, UK context to names without
"London" to help resolve ambiguous places locally. If either value is empty,
the endpoint returns HTTP 400 with a message asking for both locations.
Otherwise, it formats the addresses as a Google Routes request body and sends
it to Google. When a route is found, the app calculates an estimate and displays
the result page.

Validation currently happens on the server, not in the browser. The form in
`index.html` currently posts to `/compare-prices`; set its action to
`/prepare_route` for submissions from the page to reach this validation handler.

## Journey form behavior

The user starts by entering a pickup location and destination:

1. Enter the pickup location in the first field.
2. Enter the destination in the second field.
3. Use the submit button to send both locations.
4. If either location is blank or contains only spaces, the server rejects the
   submission with a validation message.

Example values:

```text
Pickup: King's Cross Station
Destination: London Bridge
```

When Google Routes finds a route, the app renders `route_result.html` with the
searched locations, journey duration and distance, and the estimated price.
The `/estimate_price` endpoint also accepts JSON and calculates an estimate
using the `estimation` class. Supply `duration` in minutes and `distance` in
miles, or send `ride_time_mins` and `ride_distance` (meters) from the route
details. Optional `traffic`, `isitrain`, and `availability` values adjust the
estimate. Central London rates apply when both route endpoints are within a
2-mile radius of Charing Cross; otherwise Outer London rates apply. The
estimator uses the current London day and time: Mon/Fri 07:00-11:00 add 20%,
Tue-Thu 07:00-11:00 add 10%, and Sat/Sun add 20% all day. Optional ISO `date`
and `time` values can override the current time. Central rates are £8.60 base,
£1.16 per mile, £0.13 per minute, £2.00 extras; Outer rates are £8.47 base,
£1.01 per mile, £0.11 per minute, no extras. Both have a £4.30 minimum.
The `/prepare_route` endpoint sends the locations to Google Routes with
traffic-aware routing. The response includes the traffic-aware duration,
no-traffic duration, and distance. `/get_route_info` extracts these as strings:
`ride_time` (minutes), `ride_distance` (meters), and `traffic` (the ratio of
traffic-aware duration to no-traffic duration). The `ride_time_mins` field is
also returned for compatibility.

## Customizing the form

You can update the journey fields in `index.html`:

- Change placeholder text by editing the `placeholder` attributes.
- Change the character limit by editing the `maxlength` attributes.
- Make the fields optional by removing `required`.
- Update field names or labels to fit your application.

Colors and visual spacing can be changed in `style.css`. The main page background, brand color, and card color are defined near the top of the file.

## Planned enhancements

Possible future additions include:

- JavaScript form submission
- Pickup and destination address validation
- Taxi and ride-provider price estimates
- Journey distance and travel-time calculations
- Loading, error, and no-results states
- Saved and recently used locations

## Contributing

Contributions are welcome. When extending the journey form, keep the following in mind:

- Preserve labels and server-side validation for required locations
- Check layouts on both mobile and desktop widths
- Preserve keyboard focus and reduced-motion support
- Update this README when new behavior is added
