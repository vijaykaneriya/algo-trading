"""tests/unit/test_security.py — password hashing and JWT primitives, in isolation from FastAPI/the database."""

import jwt
import pytest

from src.core.exceptions import AuthenticationError
from src.core.security import (
    BCRYPT_MAX_PASSWORD_BYTES,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

SECRET = "test-secret-key"
ALGORITHM = "HS256"


class TestPasswordHashing:
    def test_hash_password_never_returns_the_plaintext(self):
        hashed = hash_password("correct horse battery staple")
        assert hashed != "correct horse battery staple"
        assert hashed.startswith("$2b$")  # bcrypt's own format marker

    def test_verify_password_true_for_the_correct_password(self):
        hashed = hash_password("hunter22")
        assert verify_password("hunter22", hashed) is True

    def test_verify_password_false_for_the_wrong_password(self):
        hashed = hash_password("hunter22")
        assert verify_password("wrong-password", hashed) is False

    def test_verify_password_false_for_a_malformed_hash_instead_of_raising(self):
        assert verify_password("anything", "not-a-real-bcrypt-hash") is False

    def test_two_hashes_of_the_same_password_differ(self):
        # bcrypt salts per-call — this is what makes a rainbow-table attack useless.
        assert hash_password("hunter22") != hash_password("hunter22")

    def test_hash_password_rejects_a_password_over_the_bcrypt_byte_limit(self):
        too_long = "a" * (BCRYPT_MAX_PASSWORD_BYTES + 1)
        with pytest.raises(ValueError):
            hash_password(too_long)


class TestAccessTokens:
    def test_create_and_decode_round_trips_the_subject(self):
        token, _ = create_access_token(subject="user-123", secret_key=SECRET, algorithm=ALGORITHM, expires_minutes=30)
        payload = decode_access_token(token, secret_key=SECRET, algorithm=ALGORITHM)
        assert payload["sub"] == "user-123"

    def test_create_access_token_reports_the_correct_expiry(self):
        token, expires_at = create_access_token(
            subject="user-123", secret_key=SECRET, algorithm=ALGORITHM, expires_minutes=30
        )
        payload = jwt.decode(token, SECRET, algorithms=[ALGORITHM])
        assert payload["exp"] == int(expires_at.timestamp())

    def test_extra_claims_are_included(self):
        token, _ = create_access_token(
            subject="user-123",
            secret_key=SECRET,
            algorithm=ALGORITHM,
            expires_minutes=30,
            extra_claims={"username": "jdoe"},
        )
        payload = decode_access_token(token, secret_key=SECRET, algorithm=ALGORITHM)
        assert payload["username"] == "jdoe"

    def test_decode_raises_authentication_error_for_an_expired_token(self):
        token, _ = create_access_token(
            subject="user-123", secret_key=SECRET, algorithm=ALGORITHM, expires_minutes=-1
        )
        with pytest.raises(AuthenticationError):
            decode_access_token(token, secret_key=SECRET, algorithm=ALGORITHM)

    def test_decode_raises_authentication_error_for_a_bad_signature(self):
        token, _ = create_access_token(subject="user-123", secret_key=SECRET, algorithm=ALGORITHM, expires_minutes=30)
        with pytest.raises(AuthenticationError):
            decode_access_token(token, secret_key="a-different-secret", algorithm=ALGORITHM)

    def test_decode_raises_authentication_error_for_garbage_input(self):
        with pytest.raises(AuthenticationError):
            decode_access_token("not-a-jwt-at-all", secret_key=SECRET, algorithm=ALGORITHM)
