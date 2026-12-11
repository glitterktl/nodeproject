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
├── app.py                       # Flask app and Google Routes integration
├── black_cab_estimation.py      # Separate black cab fare estimator
├── test_black_cab_estimation.py # Fare estimator tests
└── README.md                    # Project documentation
```

## Run locally

1. Open a terminal in the `node project car` folder.
2. Activate the virtual environment with `source .venv/bin/activate`.
3. Install dependencies with `python -m pip install -r requirements.txt`.
4. Start Flask with `python app.py`.
5. Open `http://127.0.0.1:5001` in a browser.

The Flask app serves the `index.html` form from the repository folder above.

## Form submission and validation

Flask's `/prepare_route` endpoint trims the pickup and dropoff values, uses the
server's current local time to select the tariff, and sends the addresses to
Google Routes. It then shows the returned distance, duration, and black cab
fare estimate. Set `GOOGLE_ROUTES_KEY` in the environment to enable route
lookups. The result page includes a FREENOW UK link for black-cab booking; it
does not pre-fill the route. It also restores the Feature 7 Uber deep link, which
opens Uber's ride flow with the route locations prefilled. Set `UBER_CLIENT_ID`
if you want the link to include your Uber developer app ID.

## Journey form behavior

The user starts by entering a pickup location and destination:

1. Enter the pickup location in the first field.
2. Enter the destination in the second field.
3. Submit the form to see the route details and estimated black cab fare.

Example values:

```text
Pickup: King's Cross Station
Destination: London Bridge
```

The black cab fare calculation is implemented separately in
`black_cab_estimation.py`; it does not change the existing Uber estimate logic.
Google Routes provides total distance and duration, so the estimate uses
average journey speed to choose distance-based or time-based increments. Tariff
selection uses the app server's local clock.

## Customizing the form

You can update the journey fields in `index.html`:

- Change placeholder text by editing the `placeholder` attributes.
- Change the character limit by editing the `maxlength` attributes.
- Make the fields optional by removing `required`.
- Update field names or labels to fit your application.

Colors and visual spacing can be changed in `style.css`. The main page background, brand color, and card color are defined near the top of the file.

## Planned enhancements

Possible future additions include traffic speed data for more accurate tariff
switching.

## Contributing

Contributions are welcome. When extending the journey form, keep the following in mind:

- Preserve labels and server-side validation for required locations
- Check layouts on both mobile and desktop widths
- Preserve keyboard focus and reduced-motion support
- Update this README when new behavior is added
