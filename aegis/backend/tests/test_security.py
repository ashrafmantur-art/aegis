"""Tests for app/core/security.py.

Requires python-jose and passlib[bcrypt] (both in requirements.txt) --
unlike the other test files here, this one can't avoid the real
dependencies, since hashing and signing *are* the thing under test.
"""

from jose import jwt

from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_password_reset_token,
    decode_access_token,
    hash_password,
    verify_password,
    verify_password_reset_token,
)


def test_hash_password_does_not_return_the_plaintext():
    hashed = hash_password("correct horse battery staple")
    assert hashed != "correct horse battery staple"
    assert len(hashed) > 20  # bcrypt hashes are long; guards against a no-op stub


def test_verify_password_accepts_the_right_password():
    hashed = hash_password("correct horse battery staple")
    assert verify_password("correct horse battery staple", hashed) is True


def test_verify_password_rejects_the_wrong_password():
    hashed = hash_password("correct horse battery staple")
    assert verify_password("wrong password", hashed) is False


def test_hashing_the_same_password_twice_gives_different_hashes():
    # bcrypt salts automatically -- two hashes of the same input must
    # differ, or salting isn't actually happening.
    assert hash_password("same input") != hash_password("same input")


def test_access_token_roundtrip():
    token = create_access_token(subject="user-123", extra_claims={"role": "admin"})
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == "user-123"
    assert payload["role"] == "admin"


def test_decode_access_token_rejects_garbage():
    assert decode_access_token("not.a.real.token") is None


def test_decode_access_token_rejects_wrong_signature():
    # A token signed with a different key must not verify -- this is the
    # whole point of a signed token; if this passes, auth is broken.
    forged = jwt.encode({"sub": "attacker"}, "a-different-secret-key", algorithm=settings.ALGORITHM)
    assert decode_access_token(forged) is None


def test_password_reset_token_roundtrip():
    token = create_password_reset_token("user-123", current_hashed_password="hash-v1")
    result = verify_password_reset_token(token, current_hashed_password="hash-v1")
    assert result == "user-123"


def test_password_reset_token_is_invalidated_by_a_password_change():
    # The token embeds a fingerprint of the password hash at issue time --
    # if the password changes (hash-v1 -> hash-v2) before the token is
    # used, it must stop working even though it hasn't expired. This is
    # what lets the reset flow skip a separate revocation table.
    token = create_password_reset_token("user-123", current_hashed_password="hash-v1")
    result = verify_password_reset_token(token, current_hashed_password="hash-v2")
    assert result is None


def test_a_normal_access_token_is_not_accepted_as_a_reset_token():
    # A reset token carries a "type": "password_reset" claim a plain
    # access token doesn't -- verify_password_reset_token must reject it
    # even though both are signed with the same SECRET_KEY.
    normal_access_token = create_access_token(subject="user-123")
    assert verify_password_reset_token(normal_access_token, current_hashed_password="hash-v1") is None


def test_password_reset_token_rejects_garbage():
    assert verify_password_reset_token("not.a.real.token", current_hashed_password="hash-v1") is None
