#accounts, logging in, and login security (design doc 4: Security).
#  - passwords: at least 8 characters with a letter and a number, stored only as salted hashes
#  - too many wrong passwords in a row locks the account for a while
#  - optional multi-factor authentication with an authenticator app (6-digit codes)
#  - sessions expire (sooner for administrators, who can change parking data)

from datetime import datetime, timedelta

from backend import config
from backend.errors import NotLoggedInError, ServiceError, TooManyAttemptsError
from backend.repositories import session_repository, user_repository
from backend.security import (
    hash_password, mfa_setup_uri, new_mfa_secret, new_token, verify_password, verify_totp
)
from backend.services.user_service import get_me, to_api_user

MIN_PASSWORD_LENGTH = 8
MFA_LOGIN_MINUTES = 5 #how long you have to type the 6-digit code after entering your password


def _now():
    return datetime.now()


def _text(moment):
    return moment.isoformat(timespec="seconds")


def check_password_rules(password):
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ServiceError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")

    if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        raise ServiceError("Password must contain at least one letter and one number.")


#----- logging in -----

def login(db, username, password):
    #returns {"user", "token"} - or {"mfa_required": True, "mfa_token"} if the account uses MFA,
    #in which case the app sends the 6-digit code to complete_mfa_login with that mfa_token
    username = username.strip()

    if not username or not password:
        raise ServiceError("Please enter your username and password.")

    user = user_repository.find_by_username_or_email(db, username)

    if user is not None:
        _check_not_locked(user)

    #same message either way, so nobody can find out which usernames exist
    if user is None or not verify_password(password, user["password_hash"]):
        if user is not None:
            _record_failure(db, user)

        raise NotLoggedInError("Incorrect username or password.")

    if user["mfa_enabled"]:
        token = new_token()
        session_repository.create(db, token, user["id"], _text(_now()), mfa_pending=True)
        db.commit()
        return {"mfa_required": True, "mfa_token": token}

    user_repository.set_login_failures(db, user["id"], 0)
    return {"user": to_api_user(user), "token": start_session(db, user["id"])}


def complete_mfa_login(db, mfa_token, code):
    #second step of logging in for accounts with MFA. returns {"user", "token"}
    pending = session_repository.find(db, mfa_token) if mfa_token else None

    if pending is None or not pending["mfa_pending"]:
        raise NotLoggedInError("Please log in again.")

    if datetime.fromisoformat(pending["created_at"]) < _now() - timedelta(minutes=MFA_LOGIN_MINUTES):
        session_repository.delete(db, mfa_token)
        db.commit()
        raise NotLoggedInError("That took too long. Please log in again.")

    user = user_repository.find_by_id(db, pending["user_id"])
    _check_not_locked(user)

    if not verify_totp(user["mfa_secret"], code):
        _record_failure(db, user)
        raise NotLoggedInError("That code isn't right. Check your authenticator app and try again.")

    session_repository.delete(db, mfa_token)
    user_repository.set_login_failures(db, user["id"], 0)
    return {"user": to_api_user(user), "token": start_session(db, user["id"])}


def _check_not_locked(user):
    if user["locked_until"] and datetime.fromisoformat(user["locked_until"]) > _now():
        minutes = max(1, round((datetime.fromisoformat(user["locked_until"]) - _now()).total_seconds() / 60))
        raise TooManyAttemptsError(f"Too many wrong attempts. Try again in {minutes} minute{'s' * (minutes != 1)}.")


def _record_failure(db, user):
    failures = user["failed_logins"] + 1

    if failures >= config.MAX_FAILED_LOGINS:
        locked_until = _text(_now() + timedelta(minutes=config.LOCKOUT_MINUTES))
        user_repository.set_login_failures(db, user["id"], 0, locked_until)
    else:
        user_repository.set_login_failures(db, user["id"], failures)

    db.commit()


#----- accounts and sessions -----

def signup(db, username, email, password):
    #returns {"user", "token"} - a new account is logged in right away
    username = username.strip()
    email = email.strip()

    if not username or not email or not password:
        raise ServiceError("Please fill in every field.")

    if len(username) > 40:
        raise ServiceError("Usernames can be at most 40 characters.")

    if "@" not in email or "." not in email.split("@")[-1]:
        raise ServiceError("Please enter a valid email address.")

    check_password_rules(password)

    if user_repository.username_taken(db, username):
        raise ServiceError("That username is already taken.")

    if user_repository.email_taken(db, email):
        raise ServiceError("An account with that email already exists.")

    user_id = user_repository.create(db, username, email, hash_password(password))
    token = start_session(db, user_id) #commits the new user too

    return {"user": to_api_user(user_repository.find_by_id(db, user_id)), "token": token}


def start_session(db, user_id):
    token = new_token()
    session_repository.create(db, token, user_id, _text(_now()))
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

    session = session_repository.find(db, token)

    if session is None or session["mfa_pending"]:
        raise NotLoggedInError("Your session has ended. Please log in again.")

    user = user_repository.find_by_id(db, session["user_id"])

    if user["is_admin"]:
        lifetime = timedelta(hours=config.ADMIN_SESSION_HOURS)
    else:
        lifetime = timedelta(days=config.SESSION_DAYS)

    if datetime.fromisoformat(session["created_at"]) < _now() - lifetime:
        session_repository.delete(db, token)
        db.commit()
        raise NotLoggedInError("Your session has ended. Please log in again.")

    return user


def remove_expired_sessions(db):
    #housekeeping, run by the scheduler. the longest any session can last is SESSION_DAYS
    session_repository.delete_older_than(db, _text(_now() - timedelta(days=config.SESSION_DAYS)))
    db.commit()


#----- setting up MFA (from the Account page) -----

def start_mfa_setup(db, user):
    #makes a new secret key for the user to add to their authenticator app. MFA isn't turned on
    #until they prove it works with enable_mfa
    if user["mfa_enabled"]:
        raise ServiceError("Two-step login is already on.")

    secret = new_mfa_secret()
    user_repository.set_mfa(db, user["id"], secret, enabled=False)
    db.commit()

    return {"secret": secret, "uri": mfa_setup_uri(secret, user["username"])}


def enable_mfa(db, user, code):
    if user["mfa_enabled"]:
        raise ServiceError("Two-step login is already on.")

    if not user["mfa_secret"]:
        raise ServiceError("Start the setup first.")

    if not verify_totp(user["mfa_secret"], code):
        raise ServiceError("That code isn't right. Check your authenticator app and try again.")

    user_repository.set_mfa(db, user["id"], user["mfa_secret"], enabled=True)
    db.commit()
    return get_me(db, user)


def disable_mfa(db, user, code):
    if not user["mfa_enabled"]:
        raise ServiceError("Two-step login is already off.")

    if not verify_totp(user["mfa_secret"], code):
        raise ServiceError("That code isn't right. Check your authenticator app and try again.")

    user_repository.set_mfa(db, user["id"], None, enabled=False)
    db.commit()
    return get_me(db, user)
