"""
core/security.py

Password hashing and JWT access-token issuance/verification — the two
cryptographic primitives everything in `services/auth_service.py` and
`api/dependencies/auth.py` builds on. Kept in `core/` (not `services/`)
because these are stateless, dependency-free functions, same tier as
`core/exceptions.py` — nothing here touches the database or FastAPI.

Password hashing uses `bcrypt` directly rather than `passlib` (passlib
is unmaintained and has a known incompatibility with bcrypt>=4.1's
version-string check) — `cryptography` was already a transitive
dependency in this project, but bcrypt is the one actually doing the
hashing here.
"""

from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from src.core.exceptions import AuthenticationError

# bcrypt silently ignores/errors past 72 bytes of input — enforced as a
# real validation error at the schema layer (LoginRequest), not here;
# this constant exists so both layers agree on the same number.
BCRYPT_MAX_PASSWORD_BYTES = 72


def hash_password(password: str) -> str:
    """Hash a plaintext password for storage. Never store the return value of anything else."""
    encoded = password.encode("utf-8")
    if len(encoded) > BCRYPT_MAX_PASSWORD_BYTES:
        # Defensive — LoginRequest/CreateUserRequest already reject this
        # before it reaches here; a caller invoking hash_password()
        # directly (the seed script) still gets a clear error instead of
        # bcrypt's own less obvious one.
        raise ValueError(f"Password must be at most {BCRYPT_MAX_PASSWORD_BYTES} bytes when UTF-8 encoded.")
    return bcrypt.hashpw(encoded, bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed_password: str) -> bool:
    """Constant-time comparison against a stored bcrypt hash. Returns False (never raises) for a malformed hash — a corrupt/legacy row must fail closed, not 500."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed_password.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_access_token(
    *,
    subject: str,
    secret_key: str,
    algorithm: str,
    expires_minutes: int,
    extra_claims: dict[str, Any] | None = None,
) -> tuple[str, datetime]:
    """Issues a JWT whose `sub` claim is `subject` (the user id). Returns the encoded token AND its expiry, so the caller (AuthService.login) can report `expires_in` without re-decoding the token it just made."""
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=expires_minutes)
    payload: dict[str, Any] = {"sub": subject, "iat": now, "exp": expires_at, **(extra_claims or {})}
    token = jwt.encode(payload, secret_key, algorithm=algorithm)
    return token, expires_at


def decode_access_token(token: str, *, secret_key: str, algorithm: str) -> dict[str, Any]:
    """Decodes and verifies a JWT's signature and expiry. Raises AuthenticationError (never a raw PyJWT exception) for anything wrong with the token — expired, malformed, wrong signature — so callers never need to know PyJWT's exception hierarchy."""
    try:
        return jwt.decode(token, secret_key, algorithms=[algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Your session has expired. Please log in again.") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError() from exc
