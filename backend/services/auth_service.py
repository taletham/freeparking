from datetime import datetime

from backend.errors import NotLoggedInError, ServiceError
from backend.repositories import session_repository, user_repository
from backend.security import hash_password, new_token, verify_password
from backend.services.user_service import to_api_user

MIN_PASSWORD_LENGTH = 8


def login(db, username, password):
    #returns (user, token)
    username = username.strip()

    if not username or not password:
        raise ServiceError("Please enter your username and password.")

    user = user_repository.find_by_username_or_email(db, username)

    #same message either way, so nobody can find out which usernames exist
    if user is None or not verify_password(password, user["password_hash"]):
        raise NotLoggedInError("Incorrect username or password.")

    return to_api_user(user), start_session(db, user["id"])


def signup(db, username, email, password):
    #returns (user, token) - a new account is logged in right away
    username = username.strip()
    email = email.strip()

    if not username or not email or not password:
        raise ServiceError("Please fill in every field.")

    if "@" not in email or "." not in email.split("@")[-1]:
        raise ServiceError("Please enter a valid email address.")

    if len(password) < MIN_PASSWORD_LENGTH:
        raise ServiceError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")

    if user_repository.username_taken(db, username):
        raise ServiceError("That username is already taken.")

    if user_repository.email_taken(db, email):
        raise ServiceError("An account with that email already exists.")

    user_id = user_repository.create(db, username, email, hash_password(password))
    token = start_session(db, user_id) #commits the new user too

    return to_api_user(user_repository.find_by_id(db, user_id)), token


def start_session(db, user_id):
    token = new_token()
    session_repository.create(db, token, user_id, datetime.now().isoformat(timespec="seconds"))
    db.commit()
    return token


def logout(db, token):
    if token:
        session_repository.delete(db, token)
        db.commit()


def user_for_token(db, token):
    #the database row of whoever owns this token
    if not token:
        raise NotLoggedInError("Please log in first.")

    user_id = session_repository.find_user_id(db, token)

    if user_id is None:
        raise NotLoggedInError("Your session has ended. Please log in again.")

    return user_repository.find_by_id(db, user_id)
