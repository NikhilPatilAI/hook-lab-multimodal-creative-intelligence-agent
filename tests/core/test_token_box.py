"""OAuth tokens at rest: AES-256-GCM bound to the workspace (no database)."""

from __future__ import annotations

import base64
import os

import pytest

from hooklab_core.crypto import TokenBox, TokenBoxError

KEY = base64.b64encode(os.urandom(32)).decode()


def test_round_trip_and_ciphertext_hides_the_token() -> None:
    box = TokenBox.from_key(KEY)
    sealed = box.seal("1//refresh-token-value", aad="ws-1")
    assert "refresh-token-value" not in sealed
    assert box.open(sealed, aad="ws-1") == "1//refresh-token-value"


def test_each_seal_uses_a_fresh_nonce() -> None:
    box = TokenBox.from_key(KEY)
    assert box.seal("same", aad="ws") != box.seal("same", aad="ws")


def test_a_row_moved_to_another_workspace_does_not_open() -> None:
    box = TokenBox.from_key(KEY)
    sealed = box.seal("secret", aad="ws-1")
    with pytest.raises(TokenBoxError):
        box.open(sealed, aad="ws-2")


def test_another_key_or_tampering_does_not_open() -> None:
    sealed = TokenBox.from_key(KEY).seal("secret", aad="ws")
    other = TokenBox.from_key(base64.b64encode(os.urandom(32)).decode())
    with pytest.raises(TokenBoxError):
        other.open(sealed, aad="ws")
    raw = bytearray(base64.urlsafe_b64decode(sealed))
    raw[-1] ^= 1
    with pytest.raises(TokenBoxError):
        TokenBox.from_key(KEY).open(base64.urlsafe_b64encode(bytes(raw)).decode(), aad="ws")


@pytest.mark.parametrize("bad", ["", "not base64!!", base64.b64encode(b"short").decode()])
def test_keys_must_be_32_bytes_of_base64(bad: str) -> None:
    with pytest.raises(TokenBoxError, match="32 bytes"):
        TokenBox.from_key(bad)
