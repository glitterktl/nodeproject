# RideCompare

RideCompare is a simple page for planning a journey and comparing ride estimates. It currently provides a responsive form for entering a pickup location and destination.

## Features

### Journey input form

The journey form includes:

- Required pickup location and destination fields
- A 200-character limit for each location
- Address-friendly browser autocomplete
- A clear route layout with pickup and destination markers
- A location-swap control and a loading state while the route is checked

The browser checks that both locations are filled in before the form can be submitted.
The form posts to Flask's `/prepare_route` endpoint, and the page assets live in
`node project car/static/`.

### Responsive and accessible design

- Adapts to desktop and mobile screen sizes
- Uses visible labels for both location fields
- Includes a clear keyboard focus state for controls
- Honors the visitor's reduced-motion preference
- Uses semantic page sections and an accessible brand link

## Project structure

```text
.
├── index.html                    # Page structure and journey form
├── node project car/
│   └── static/
│       ├── app.js                # Location swap and submit feedback
│       └── style.css             # Layout, colors, and responsive styles
└── README.md                     # Project documentation
```

## Run locally

Run the Flask app from `node project car` to submit routes and view results.
Opening `index.html` directly previews the page, but the form needs Flask to
process a journey.

The interface uses plain HTML, CSS, and JavaScript with no front-end build step
or additional dependencies.

## Browser validation

The form uses built-in browser validation and a small JavaScript enhancement:

- Leaving either location empty prevents submission.
- The pickup and destination inputs accept no more than 200 characters.
- The swap button exchanges pickup and destination values.
- Submitting displays a loading state while the route is checked.

Form submission remains a normal POST to the Flask backend.

## Journey form behavior

The user starts by entering a pickup location and destination:

1. Enter the pickup location in the first field.
2. Enter the destination in the second field.
3. Use the **Compare prices** button after both fields pass browser validation.

Example values:

```text
Pickup: King's Cross Station
Destination: London Bridge
```

At the moment, the form is a front-end entry step only. It does not send the locations to a server or calculate or compare ride prices.

## Customizing the form

You can update the journey fields in `index.html`:

- Change placeholder text by editing the `placeholder` attributes.
- Change the character limit by editing the `maxlength` attributes.
- Make the fields optional by removing `required`.
- Update field names or labels to fit your application.

Colors and visual spacing can be changed in `style.css`. The page uses a dark navy and black base with electric-blue accents and a lime-yellow glow; its palette and card surface are defined near the top of the file.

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

- Preserve labels and browser validation for accessible input
- Check layouts on both mobile and desktop widths
- Preserve keyboard focus and reduced-motion support
- Update this README when new behavior is added
