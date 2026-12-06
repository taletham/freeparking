#password hashing and login tokens (NFR-3.1.4: user information protected through hashing).
#passwords are never stored - only a salted PBKDF2-SHA256 hash of them

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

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


#----- multi-factor authentication (design doc 4: Security) -----
#standard authenticator-app codes (TOTP, RFC 6238): Google Authenticator, Microsoft Authenticator,
#Authy, 1Password... all work. the app and the server share a secret key, and both turn
#"secret + current 30-second window" into the same 6-digit code

TOTP_STEP_SECONDS = 30
TOTP_DIGITS = 6


def new_mfa_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii") #32 letters/digits


def totp_code(secret, for_time=None):
    counter = int((time.time() if for_time is None else for_time) // TOTP_STEP_SECONDS)
    digest = hmac.new(base64.b32decode(secret), struct.pack(">Q", counter), hashlib.sha1).digest()

    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(number % 10 ** TOTP_DIGITS).zfill(TOTP_DIGITS)


def verify_totp(secret, code, for_time=None):
    #accepts the code for now, 30 seconds ago, or 30 seconds from now (phone clocks drift a little)
    code = "".join(character for character in str(code) if character.isdigit())
    now = time.time() if for_time is None else for_time

    return len(code) == TOTP_DIGITS and any(
        hmac.compare_digest(totp_code(secret, now + drift * TOTP_STEP_SECONDS), code)
        for drift in (-1, 0, 1)
    )


def mfa_setup_uri(secret, username):
    #what an authenticator app's "enter a setup key" / QR code expects
    return f"otpauth://totp/FreeParKing:{quote(username)}?secret={secret}&issuer=FreeParKing"
