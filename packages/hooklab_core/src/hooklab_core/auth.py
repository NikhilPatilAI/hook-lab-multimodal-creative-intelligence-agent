"""Passwords, bearer tokens and email checks for basic auth (M4; M13 adds OAuth).

Passwords are hashed with argon2id. Bearer tokens are random and only their SHA-256 is stored,
so a leaked database row cannot be replayed as a token.
"""

from __future__ import annotations

import hashlib
import re
import secrets
from typing import Final

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

MIN_PASSWORD_LENGTH: Final = 10
MAX_PASSWORD_LENGTH: Final = 256
MAX_EMAIL_LENGTH: Final = 254
TOKEN_PREFIX: Final = "hl_"  # noqa: S105 (a public marker on every token, not a secret)

_HASHER: Final = PasswordHasher()
_EMAIL: Final = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def check_password_policy(password: str) -> None:
    """Raise ``ValueError`` unless the password has 10 to 256 characters."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Use at least {MIN_PASSWORD_LENGTH} characters.")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"Use at most {MAX_PASSWORD_LENGTH} characters.")


def hash_password(password: str) -> str:
    """argon2id hash in PHC string form."""
    return _HASHER.hash(password)


def verify_password(stored_hash: str, password: str) -> bool:
    """True when the password matches; never raises on a malformed stored hash."""
    try:
        return _HASHER.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def dummy_verify(password: str) -> None:
    """Spend the same time as a real check, so a login for an unknown email is not faster."""
    verify_password(_DUMMY_HASH, password)


def hash_token(token: str) -> str:
    """SHA-256 hex of a bearer token: what the database stores."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_token() -> tuple[str, str]:
    """A fresh bearer token and its hash. Show the token once; store only the hash."""
    token = TOKEN_PREFIX + secrets.token_urlsafe(32)
    return token, hash_token(token)


def normalize_email(raw: str) -> str:
    """Lower case, trimmed email; ``ValueError`` when it does not look like one."""
    email = raw.strip().lower()
    if len(email) > MAX_EMAIL_LENGTH or not _EMAIL.match(email):
        raise ValueError("Enter a valid email address.")
    return email


_DUMMY_HASH: Final = hash_password("hooklab-timing-equaliser")


API_KEY_PREFIX: Final = "hlk_"


def new_api_key() -> tuple[str, str]:
    """A fresh MCP API key and its hash. Shown once at creation; only the hash is stored."""
    key = API_KEY_PREFIX + secrets.token_urlsafe(32)
    return key, hash_token(key)
