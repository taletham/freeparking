#password hashing and login tokens (NFR-3.1.4: user information protected through hashing).
#passwords are never stored - only a salted PBKDF2-SHA256 hash of them

import hashlib
import hmac
import secrets

HASH_ITERATIONS = 200_000 #makes guessing passwords from a stolen database very slow


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, HASH_ITERATIONS)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password, stored_hash):
    salt_hex, digest_hex = stored_hash.split("$")
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), HASH_ITERATIONS)
    return hmac.compare_digest(digest.hex(), digest_hex) #constant-time comparison


def new_token():
    #random login token the app sends back as "Authorization: Bearer <token>"
    return secrets.token_urlsafe(32)
