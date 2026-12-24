# Third-Party Notices

MediLink's own source code is released under the MIT License (see `LICENSE`).
The project depends on the following third-party software and data services.
Each remains under its own license; the copyright of each belongs to its
respective authors.

## Python packages (`requirements.txt`)

| Package | Version | License |
| --- | --- | --- |
| Flask | 3.1.3 | BSD-3-Clause |
| Werkzeug | 3.1.9 | BSD-3-Clause |
| Jinja2 | 3.1.6 | BSD-3-Clause |
| MarkupSafe | 3.0.4 | BSD-3-Clause |
| itsdangerous | 2.2.0 | BSD-3-Clause |
| click | 8.5.1 | BSD-3-Clause |
| blinker | 1.9.0 | MIT |
| Flask-WTF | 1.3.0 | BSD-3-Clause |
| WTForms | 3.3.2 | BSD-3-Clause |
| Flask-Limiter | 4.1.1 | MIT |
| PyMySQL | 1.2.4 | MIT |
| python-dotenv | 1.2.4 | BSD-3-Clause |
| cryptography | 44.0.0 | Apache-2.0 OR BSD-3-Clause |
| qrcode | 8.2 | BSD-3-Clause |

Development-only package (`requirements-dev.txt`):

| Package | Version | License |
| --- | --- | --- |
| coverage | 7.18.0 | Apache-2.0 |

## Front-end libraries loaded from CDNs

| Library | Version | License | Used on |
| --- | --- | --- | --- |
| Lucide icons | 0.468.0 | ISC | All pages (`base.html`) |
| Leaflet | 1.9.4 | BSD-2-Clause | Interactive map (`map.html`) |
| Inter (Google Fonts) | — | SIL Open Font License 1.1 | All pages |
| Plus Jakarta Sans (Google Fonts) | — | SIL Open Font License 1.1 | All pages |

## Map data and routing services

| Service | Attribution | Used for |
| --- | --- | --- |
| OpenStreetMap tiles | © OpenStreetMap contributors, Open Database License (ODbL) 1.0 | Base map in Leaflet |
| FOSSGIS OSRM demo servers (`routing.openstreetmap.de`) | Public demo service, OSRM (BSD-2-Clause) | Walking, cycling and driving routes |
| OpenRouteService | API terms of the configured account | Optional directions provider when `OPENROUTE_API_KEY` is set |

## External navigation links (Google Maps)

The Facility Map's **Start Navigation** button (trauma centres) and the
**Open in Navigation** / **Get directions** buttons on hospital profiles and
emergency finder results open Google Maps in a new browser tab
(`google.com/maps/dir/` or `google.com/maps/search/`). MediLink does not embed
the Google Maps JavaScript SDK and does not send location data to Google from
its server.

The Facility Map builds the outbound URL in the user's browser. For **Start
Navigation**, the `origin` parameter contains the user's latitude and longitude
when they have shared their location, or Kathmandu's default coordinates
(`27.688, 85.318`) when location is unavailable or denied, and `destination`
contains the facility's latitude and longitude. The profile and emergency
finder links send only the facility name and address as a search query, without
the user's coordinates. Google receives these URL parameters and standard
request data such as IP address and user agent when the link is clicked, under
the [Google Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms)
and [Google Privacy Policy](https://policies.google.com/privacy). Google Maps
is a trademark of Google LLC.

## External AI service

MediBot can forward a user's chat message to the Google Gemini API when
`MEDIBOT_API_KEY` is configured. Use of that service is governed by the Google
APIs Terms of Service; the key is supplied by the operator through `.env` and is
never committed to the repository.

## Project-authored assets

All CSS, JavaScript and Jinja templates under `app/static` and `app/templates`
were written by the MediLink team for this project, unless noted above.
