"""Passwords (argon2id), bearer tokens (stored only as SHA-256) and email checks."""

from __future__ import annotations

import pytest

from hooklab_core.auth import (
    MIN_PASSWORD_LENGTH,
    TOKEN_PREFIX,
    check_password_policy,
    hash_password,
    hash_token,
    new_token,
    normalize_email,
    verify_password,
)


def test_password_round_trip_uses_argon2id() -> None:
    stored = hash_password("correct horse battery")
    assert stored.startswith("$argon2id$")
    assert verify_password(stored, "correct horse battery")
    assert not verify_password(stored, "correct horse batterY")


def test_verify_rejects_garbage_hash_without_raising() -> None:
    assert not verify_password("not-a-hash", "whatever123")


def test_same_password_hashes_differently() -> None:
    assert hash_password("same password!") != hash_password("same password!")


@pytest.mark.parametrize("password", ["", "short", "x" * (MIN_PASSWORD_LENGTH - 1), "y" * 257])
def test_password_policy_rejects(password: str) -> None:
    with pytest.raises(ValueError):
        check_password_policy(password)


def test_password_policy_accepts_ten_characters() -> None:
    check_password_policy("a" * MIN_PASSWORD_LENGTH)


def test_new_token_is_prefixed_and_only_its_hash_is_kept() -> None:
    token, digest = new_token()
    assert token.startswith(TOKEN_PREFIX)
    assert len(token) > 40
    assert digest == hash_token(token)
    assert token not in digest
    assert len(digest) == 64


def test_tokens_are_unique() -> None:
    assert len({new_token()[0] for _ in range(50)}) == 50


@pytest.mark.parametrize(
    ("raw", "expected"),
    [(" Nikhil@Example.COM ", "nikhil@example.com"), ("a.b+c@x.co.in", "a.b+c@x.co.in")],
)
def test_normalize_email(raw: str, expected: str) -> None:
    assert normalize_email(raw) == expected


@pytest.mark.parametrize("raw", ["", "no-at-sign", "a@b", "a b@c.com", "@x.com", "a@" + "x" * 300])
def test_normalize_email_rejects(raw: str) -> None:
    with pytest.raises(ValueError):
        normalize_email(raw)
