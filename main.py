import os
import random
import secrets
import shutil
from functools import wraps
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.exceptions import HTTPException

# Load local credentials without overwriting existing environment variables.
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=False)

app = Flask(__name__)

# Keep the supplied cafe database as an unchanged starter dataset.
# On the first run, copy it to Flask's private instance directory.
instance_dir = Path(app.instance_path)
instance_dir.mkdir(parents=True, exist_ok=True)
database_path = instance_dir / "cafes.db"
if not database_path.exists():
    shutil.copyfile(BASE_DIR / "cafes.db", database_path)

# Use an absolute path so the database works regardless of the working directory.
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{database_path.as_posix()}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["CAFE_API_KEY"] = os.getenv("CAFE_API_KEY", "")
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024

db = SQLAlchemy(app)


# Database model: each row represents a cafe and its available amenities.
class Cafe(db.Model):
    __tablename__ = "cafe"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(250), unique=True, nullable=False)
    map_url = db.Column(db.String(500), nullable=False)
    img_url = db.Column(db.String(500), nullable=False)
    location = db.Column(db.String(250), nullable=False)
    seats = db.Column(db.String(250), nullable=True)
    has_toilet = db.Column(db.Boolean, nullable=False)
    has_wifi = db.Column(db.Boolean, nullable=False)
    has_sockets = db.Column(db.Boolean, nullable=False)
    can_take_calls = db.Column(db.Boolean, nullable=False)
    coffee_price = db.Column(db.String(250), nullable=True)

    def to_dict(self):
        # Convert the SQLAlchemy object into a dictionary for JSON responses.
        dictionary = {}
        for column in self.__table__.columns:
            dictionary[column.name] = getattr(self, column.name)
        return dictionary


# Keep API errors consistent and avoid exposing internal exception details.
def api_error(message, status):
    return jsonify(error=message), status


@app.errorhandler(HTTPException)
def handle_http_error(error):
    # Preserve framework-generated headers (such as Allow for a 405 response).
    response = error.get_response()
    response.data = app.json.dumps({"error": error.description})
    response.content_type = "application/json"
    return response


@app.errorhandler(SQLAlchemyError)
def handle_database_error(error):
    # Roll back unfinished changes so the database session can recover.
    db.session.rollback()
    app.logger.error("Database operation failed: %s", type(error).__name__)
    return api_error("A database error occurred.", 500)


# Protect write operations with a key stored outside the source code.
def require_api_key(view):
    @wraps(view)
    def protected_view(*args, **kwargs):
        expected = app.config["CAFE_API_KEY"]
        if not expected.strip():
            # Fail closed when the owner has not configured a key.
            return api_error("Write operations are not configured.", 503)

        supplied = request.headers.get("X-API-Key", "")
        # Compare bytes to support non-ASCII values without a comparison error.
        if not secrets.compare_digest(supplied.encode(), expected.encode()):
            return api_error("A valid X-API-Key header is required.", 403)
        return view(*args, **kwargs)

    return protected_view


# Accept JSON objects or Postman form data, but reject malformed input.
def get_payload():
    if request.is_json:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise ValueError("Send a valid JSON object.")
        return data
    return request.form


# Validate text fields before storing them in the database.
def read_text(data, field, max_length=250, required=True):
    value = data.get(field)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise ValueError(f"'{field}' is required.")
        return None
    if not isinstance(value, str) or len(value.strip()) > max_length:
        raise ValueError(f"'{field}' must be text of at most {max_length} characters.")
    return value.strip()


# Only accept website links; the API stores them and does not fetch them.
def read_url(data, field):
    value = read_text(data, field, max_length=500)
    try:
        url = urlsplit(value)
        valid = url.scheme in ("http", "https") and bool(url.hostname)
        valid = valid and url.username is None and url.password is None
    except ValueError:
        valid = False
    if not valid or any(char.isspace() for char in value):
        raise ValueError(f"'{field}' must be a valid HTTP or HTTPS URL.")
    return value


# Form values arrive as strings. bool('false') would incorrectly return True.
# Explicit conversion ensures false/0/no are actually stored as False.
def read_bool(data, field):
    value = data.get(field)
    if isinstance(value, bool):
        return value
    if isinstance(value, (str, int)):
        normalised = str(value).strip().lower()
        if normalised in ("true", "1", "yes"):
            return True
        if normalised in ("false", "0", "no"):
            return False
    raise ValueError(f"'{field}' must be true or false (or 1/0, yes/no).")


# Preserve the field names used by the original Postman form requests.
def normalise_cafe_fields(data):
    fields = dict(data)
    aliases = {
        "loc": "location",
        "toilet": "has_toilet",
        "wifi": "has_wifi",
        "sockets": "has_sockets",
        "calls": "can_take_calls",
    }
    for original, standard in aliases.items():
        if standard not in fields and original in fields:
            fields[standard] = fields[original]
    return fields


# Home: render the simple welcome page and links to the read-only endpoints.
@app.route("/", methods=["GET"])
def home():
    return render_template("index.html")


# HTTP GET - return one randomly selected cafe from the dataset.
@app.route("/random", methods=["GET"])
def random_cafe():
    cafes = db.session.execute(db.select(Cafe)).scalars().all()
    if not cafes:
        return api_error("No cafes are available.", 404)
    selected_cafe = random.choice(cafes)
    return jsonify(cafe=selected_cafe.to_dict())


# HTTP GET - return every cafe as a list of JSON objects.
@app.route("/all", methods=["GET"])
def all_cafes():
    cafes = db.session.execute(db.select(Cafe).order_by(Cafe.id)).scalars().all()
    return jsonify(cafes=[cafe.to_dict() for cafe in cafes])


# HTTP GET - find all cafes in a location, ignoring capitalisation.
@app.route("/search", methods=["GET"])
def search_cafe_location():
    location = request.args.get("loc", "").strip()
    if not location or len(location) > 250:
        return api_error("Provide a location using the 'loc' query parameter.", 400)

    cafes = db.session.execute(
        db.select(Cafe)
        .where(func.lower(Cafe.location) == location.lower())
        .order_by(Cafe.id)
    ).scalars().all()

    if not cafes:
        return api_error("No cafes found in that location.", 404)
    return jsonify(cafes=[cafe.to_dict() for cafe in cafes])


# HTTP POST - create a new cafe from a JSON or form request.
@app.route("/add", methods=["POST"])
@require_api_key
def add_cafe_location():
    try:
        data = normalise_cafe_fields(get_payload())
        new_cafe = Cafe(
            name=read_text(data, "name"),
            map_url=read_url(data, "map_url"),
            img_url=read_url(data, "img_url"),
            location=read_text(data, "location"),
            seats=read_text(data, "seats"),
            has_toilet=read_bool(data, "has_toilet"),
            has_wifi=read_bool(data, "has_wifi"),
            has_sockets=read_bool(data, "has_sockets"),
            can_take_calls=read_bool(data, "can_take_calls"),
            coffee_price=read_text(data, "coffee_price", required=False),
        )
    except ValueError as error:
        return api_error(str(error), 400)

    # Persist the new row; cafe names must be unique in the supplied schema.
    db.session.add(new_cafe)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return api_error("The cafe could not be added. Check for a duplicate name.", 409)

    return jsonify(response={"success": "Cafe added."}, cafe=new_cafe.to_dict()), 201


# HTTP PATCH - change only the coffee price of an existing cafe.
@app.route("/update-price/<int:cafe_id>", methods=["PATCH"])
@require_api_key
def update_price(cafe_id):
    try:
        data = get_payload()
        # Support both the original query parameter and a JSON/form body.
        price = read_text(
            {"new_price": data.get("new_price", request.args.get("new_price"))},
            "new_price",
        )
    except ValueError as error:
        return api_error(str(error), 400)

    # Retrieve the record by its primary key using SQLAlchemy's session API.
    cafe = db.session.get(Cafe, cafe_id)
    if cafe is None:
        return api_error("Cafe not found.", 404)

    cafe.coffee_price = price
    db.session.commit()
    return jsonify(response={"success": "Coffee price updated."}, cafe=cafe.to_dict())


# HTTP DELETE - remove a cafe when it is reported closed.
@app.route("/report-closed/<int:cafe_id>", methods=["DELETE"])
@require_api_key
def delete_cafe(cafe_id):
    cafe = db.session.get(Cafe, cafe_id)
    if cafe is None:
        return api_error("Cafe not found.", 404)

    # The key is checked before accessing or deleting the record.
    db.session.delete(cafe)
    db.session.commit()
    return jsonify(response={"success": "Cafe deleted."})


# Start a local development server, with debug mode disabled by default.
# The Flask CLI can also run this application with: flask --app main run
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
