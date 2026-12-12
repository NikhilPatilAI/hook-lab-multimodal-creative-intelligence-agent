"""Secrets at rest: OAuth tokens sealed with AES-256-GCM (M12).

The key comes from ``HOOKLAB_TOKEN_KEY`` (32 random bytes, base64). Each seal draws a fresh
96-bit nonce and binds the ciphertext to ``aad`` (the workspace id), so a row copied into
another workspace does not open. Values never reach logs, exports or API answers.
"""

from __future__ import annotations

import base64
import binascii
import os
from typing import Final

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_NONCE_BYTES: Final = 12
_VERSION: Final = b"\x01"


class TokenBoxError(ValueError):
    """A bad key, or a sealed value that does not open with this key and context."""


class TokenBox:
    def __init__(self, key: bytes) -> None:
        if len(key) != 32:
            raise TokenBoxError("HOOKLAB_TOKEN_KEY must be 32 bytes, base64 encoded.")
        self._aead = AESGCM(key)

    @classmethod
    def from_key(cls, encoded: str) -> TokenBox:
        try:
            raw = base64.b64decode(encoded.strip(), validate=True)
        except (binascii.Error, ValueError) as exc:
            raise TokenBoxError("HOOKLAB_TOKEN_KEY must be 32 bytes, base64 encoded.") from exc
        return cls(raw)

    def seal(self, plaintext: str, *, aad: str) -> str:
        nonce = os.urandom(_NONCE_BYTES)
        sealed = self._aead.encrypt(nonce, plaintext.encode("utf-8"), aad.encode("utf-8"))
        return base64.urlsafe_b64encode(_VERSION + nonce + sealed).decode("ascii")

    def open(self, sealed: str, *, aad: str) -> str:
        try:
            raw = base64.urlsafe_b64decode(sealed.encode("ascii"))
        except (binascii.Error, ValueError) as exc:
            raise TokenBoxError("Sealed value is not valid.") from exc
        if len(raw) < 1 + _NONCE_BYTES + 16 or raw[:1] != _VERSION:
            raise TokenBoxError("Sealed value is not valid.")
        nonce, body = raw[1 : 1 + _NONCE_BYTES], raw[1 + _NONCE_BYTES :]
        try:
            return self._aead.decrypt(nonce, body, aad.encode("utf-8")).decode("utf-8")
        except InvalidTag as exc:
            raise TokenBoxError("Sealed value does not open with this key.") from exc
