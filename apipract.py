import argparse
import json

from main import Cafe, app, db


# A small SQLAlchemy practice script for looking up a cafe by its primary key.
# Reuse the same model and database configuration as the main API.
def show_cafe(cafe_id):
    # A standalone script needs an application context for database access.
    with app.app_context():
        cafe = db.session.get(Cafe, cafe_id)

        # A missing ID returns None rather than an exception.
        if cafe is None:
            print(f"No cafe found with ID {cafe_id}.")
            return

        # Serialize the row as readable JSON without changing the database.
        print(json.dumps(cafe.to_dict(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    # Accept a cafe ID from the command line; the default exists in the seed data.
    parser = argparse.ArgumentParser(description="Look up a cafe by ID.")
    parser.add_argument("cafe_id", type=int, nargs="?", default=1)
    args = parser.parse_args()
    show_cafe(args.cafe_id)
