# Cafe & WiFi API

**Find your next coffee spot — with the amenities that matter.**

A Python-based REST API that makes it easier to discover cafes for remote work, studying, meeting friends or enjoying a coffee. Instead of checking individual venues for Wi-Fi, power sockets and seating, a client can retrieve structured cafe information through a single API.

Originally developed as part of Day 66 of my Python bootcamp, this project explores how a web service connects to a database, handles HTTP requests and returns information that other applications can use.

## What it does

- **Discover cafes:** Browse the complete collection or get a random cafe recommendation.
- **Search by location:** Retrieve all matching cafes in a neighbourhood, without worrying about capitalisation.
- **Explore amenities:** View Wi-Fi, power sockets, seating, toilets, suitability for calls, coffee prices, map links and image links.
- **Maintain cafe information:** Add cafes, update coffee prices and remove closed venues using authenticated requests.
- **Integrate with other applications:** Consume structured JSON responses from a website, mobile application or another service.

The supplied starter database contains 22 cafe records, primarily in London, with one New Zealand entry. It is a sample dataset rather than a live directory; amenities, links and prices may have changed.

## Project highlights

| Capability | Implementation |
| --- | --- |
| REST API design | HTTP GET, POST, PATCH and DELETE endpoints |
| Database integration | SQLite persistence and SQLAlchemy ORM |
| Data processing | Database records converted into JSON responses |
| Business rules | Location matching, input validation, duplicate-name handling and partial price updates |
| API access control | Public read endpoints and API-key-protected write endpoints |
| Developer experience | Simple welcome page, endpoint documentation and an importable Postman collection |

## How it works

```mermaid
flowchart LR
    A[Client or Postman] -->|HTTP request| B[Flask API]
    B --> C[Validation and routing]
    C --> D[SQLAlchemy ORM]
    D <--> E[(SQLite cafe database)]
    D --> F[JSON response]
    F --> A
```

The Flask application receives a request, applies the relevant validation and business rules, retrieves or updates the SQLite data through SQLAlchemy and returns a JSON response. Write requests require an API key before the database is changed.

## Tech stack

Python · Flask · Flask-SQLAlchemy · SQLAlchemy · SQLite · HTML/CSS · Postman · python-dotenv

## Run locally

Requirements: Python 3.10 or newer, and a terminal or IDE such as PyCharm. No external service accounts are required.

1. Download or clone this repository and open its root folder.
2. Create a virtual environment:

   ```bash
   python -m venv .venv
   ```

   Activate it on macOS/Linux with `source .venv/bin/activate`, or on Windows PowerShell with `.venv\Scripts\Activate.ps1`.
3. Install the dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```
4. Start the application:

   ```bash
   python main.py
   ```
5. Open <http://127.0.0.1:5000/> to explore the API welcome page. Try <http://127.0.0.1:5000/all> for the full collection or <http://127.0.0.1:5000/search?loc=Peckham> for a location search.

The first run copies the supplied `cafes.db` into `instance/cafes.db`. All changes go to that local working copy. The original starter database remains unchanged and the `instance/` folder is excluded from Git.

## API endpoints

Base URL: `http://127.0.0.1:5000`

| Method | Endpoint | What it does | API key |
| --- | --- | --- | --- |
| GET | `/` | Open the API welcome page | No |
| GET | `/random` | Return one randomly selected cafe | No |
| GET | `/all` | Return all cafes | No |
| GET | `/search?loc=Peckham` | Return cafes in a matching location | No |
| POST | `/add` | Create a cafe | Yes |
| PATCH | `/update-price/<cafe_id>` | Update a cafe's coffee price | Yes |
| DELETE | `/report-closed/<cafe_id>` | Remove a closed cafe | Yes |

### Example response

`GET /search?loc=Peckham` returns a JSON object containing a `cafes` array. Each record includes fields such as `id`, `name`, `location`, `map_url`, `img_url`, `seats`, `has_wifi`, `has_sockets`, `has_toilet`, `can_take_calls` and `coffee_price`.

`GET /random` returns a single record under the `cafe` key. Location matching is case-insensitive and matches the full stored location name.

### Configure access for write operations

Reading cafe data does not require a key. To enable adding, updating or deleting records, set a private `CAFE_API_KEY` in your environment.

Generate a random key locally:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Copy `.env.example` to `.env` and fill in the value:

```dotenv
CAFE_API_KEY=YOUR_OWN_GENERATED_KEY
```

Alternatively, set `CAFE_API_KEY` in your IDE's run configuration (PyCharm: Run → Edit Configurations → Environment variables). Restart the application after changing it.

For write requests, send your own value in the HTTP header `X-API-Key`. Do not send credentials as query parameters or commit `.env` to GitHub. Without a configured key, the API remains read-only.

### Add a cafe

Send `POST /add` with `Content-Type: application/json` and `X-API-Key` headers. Example body (illustrative venue):

```json
{
  "name": "Example Coffee Studio",
  "map_url": "https://example.com/map",
  "img_url": "https://example.com/cafe.jpg",
  "location": "Peckham",
  "seats": "20-30",
  "has_toilet": true,
  "has_wifi": true,
  "has_sockets": true,
  "can_take_calls": false,
  "coffee_price": "£3.50"
}
```

All fields are required for creating a cafe except `coffee_price`. Cafe names must be unique. Map and image URLs must use HTTP or HTTPS. The API also accepts form data, including the original aliases `loc`, `toilet`, `wifi`, `sockets` and `calls`. Boolean values can be `true/false`, `1/0` or `yes/no`.

### Update a coffee price

Send `PATCH /update-price/<cafe_id>` with an `X-API-Key` header and a JSON body:

```json
{"new_price": "£3.75"}
```

You can also provide `new_price` as a form value or a query parameter. A price is stored as display text so the currency symbol is retained.

### Remove a closed cafe

Send `DELETE /report-closed/<cafe_id>` with your `X-API-Key` header. Replace `<cafe_id>` with the actual numeric ID of the cafe you want to remove. This deletes the record from the local working database.

### Response codes

| Status | Meaning |
| --- | --- |
| `200 OK` | Successful read, update or deletion |
| `201 Created` | Cafe added successfully |
| `400 Bad Request` | Missing or invalid request data |
| `403 Forbidden` | Missing or incorrect API key |
| `404 Not Found` | No matching cafe or location |
| `405 Method Not Allowed` | Unsupported HTTP method for the endpoint |
| `409 Conflict` | Cafe could not be created because of a database constraint |
| `413 Content Too Large` | Request exceeds the size limit |
| `500 Internal Server Error` | Database operation failed |
| `503 Service Unavailable` | Write access has not been configured |

## Explore with Postman

Import [`Cafe_WiFi_API.postman_collection.json`](Cafe_WiFi_API.postman_collection.json) into Postman. The collection includes requests for browsing, searching, creating, updating and deleting cafes. The `base_url` variable defaults to the local server. Set `api_key` locally for write requests; do not export or publish populated credentials. Set `cafe_id` to the ID of a record you intend to modify before using PATCH or DELETE.

## Repository structure

```text
cafe_wifi_api/
├── main.py                            # API, data model and routes
├── apipract.py                        # Standalone database lookup practice
├── cafes.db                           # Original starter database
├── templates/
│   └── index.html                     # API welcome page
├── Cafe_WiFi_API.postman_collection.json
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

To look up a cafe directly from the database without making an HTTP request, run `python apipract.py 1`. Replace `1` with the cafe ID of your choice.

## Project scope and acknowledgements

This is a local portfolio project, not a deployed directory or a live source of cafe information. It demonstrates backend development and RESTful CRUD operations rather than a complete production service. The development server is intended for local use only.

Developed as part of Day 66: Build an API with RESTful Routing, from the 100 Days of Code Python bootcamp. I used [this GitHub reference](https://github.com/Mikerniker/100_Days_of_Python/tree/main/Day66) for comparison and as a starting point for the welcome-page concept. The main implementation builds on my own bootcamp solution.

For framework documentation: [Flask](https://flask.palletsprojects.com/) · [Flask-SQLAlchemy](https://flask-sqlalchemy.palletsprojects.com/) · [Postman](https://www.postman.com/).
