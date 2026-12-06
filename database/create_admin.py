#creates an administrator account (or makes an existing account an administrator).
#a real deployment (FREEPARKING_DEMO=0) starts with no accounts, so run this once to get in:
#
#   python -m database.create_admin <username> <email>
#
#it asks for the password without showing it

import getpass
import sys

from backend.security import hash_password
from backend.services.auth_service import check_password_rules
from backend.errors import ServiceError
from database.database import connect, init_db


def create_admin(username, email, password):
    check_password_rules(password)
    init_db()

    db = connect()

    try:
        existing = db.execute(
            "SELECT id FROM users WHERE username = ? OR email = ?", (username, email)
        ).fetchone()

        if existing:
            db.execute("UPDATE users SET is_admin = 1 WHERE id = ?", (existing["id"],))
            message = f"{username} is now an administrator."
        else:
            db.execute(
                "INSERT INTO users (username, email, password_hash, is_admin) VALUES (?, ?, ?, 1)",
                (username, email, hash_password(password))
            )
            message = f"Created administrator {username}."

        db.commit()
        return message
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python -m database.create_admin <username> <email>")
        sys.exit(1)

    password = getpass.getpass("Password: ")

    if password != getpass.getpass("Password again: "):
        print("The passwords don't match.")
        sys.exit(1)

    try:
        print(create_admin(sys.argv[1], sys.argv[2], password))
    except ServiceError as error:
        print(error.message)
        sys.exit(1)
