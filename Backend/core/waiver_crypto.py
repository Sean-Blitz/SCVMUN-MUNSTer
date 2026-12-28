"""Envelope encryption for signed waiver data.

Each ``waiver_signatures`` row owns a random 256-bit data-encryption key (DEK). The
participant's answers, typed names and amendment history are serialised as one JSON
document and encrypted with that DEK using AES-256-GCM. The DEK itself is encrypted with
the deployment's master key (the key-encryption key, or KEK) and stored beside the
ciphertext in ``wrapped_data_key``. The master key lives only in ``WAIVER_MASTER_KEY``.

This is what "envelope encryption" means here:

    WAIVER_MASTER_KEY  ->  wraps per-signature DEKs
    per-signature DEK  ->  encrypts one signature's sensitive payload

The row's form and account ids are bound into the authenticated data for both layers, so
a ciphertext copied onto a different signature row cannot be decrypted there. Deleting a
signature row deletes its wrapped DEK as well; an old ciphertext without that key cannot
be opened by this application.

The master key is read from the environment on every call, not at import time, because
the tests import application modules before they set up their throwaway environment. It
is intentionally never generated automatically: a new random key every process start
would silently make existing signatures unreadable.
"""

from __future__ import annotations

import base64
import binascii
import json
import os
import secrets
from dataclasses import dataclass
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MASTER_KEY_ENV = "WAIVER_MASTER_KEY"

_KEY_BYTES = 32
_NONCE_BYTES = 12
_ENVELOPE_VERSION = b"\x01"
_KEY_AAD_PREFIX = "scvmun.waiver-key.v1"
_PAYLOAD_AAD_PREFIX = "scvmun.waiver-payload.v1"


class WaiverCryptoError(Exception):
    """The base failure for unreadable ciphertext or an unusable master key."""


class MasterKeyUnavailable(WaiverCryptoError):
    """``WAIVER_MASTER_KEY`` is absent, so no waiver payload can be encrypted/decrypted."""


class InvalidMasterKey(WaiverCryptoError):
    """``WAIVER_MASTER_KEY`` is present but is not the base64 of 32 bytes."""


class InvalidCiphertext(WaiverCryptoError):
    """A stored envelope is corrupt, tampered with, or was made under another key."""


@dataclass(frozen=True)
class WaiverSecrets:
    """The part of a signature that must never be readable from a database dump."""

    answers: dict[str, str]
    signature_name: str
    signatures: list[dict[str, Any]]
    amendments: list[dict[str, Any]]

    def as_dict(self) -> dict[str, Any]:
        return {
            "answers": self.answers,
            "signature_name": self.signature_name,
            "signatures": self.signatures,
            "amendments": self.amendments,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "WaiverSecrets":
        """Rebuild the shape, refusing payloads the application never writes.

        Decrypting authenticates the bytes but does not prove that the plaintext still
        matches this schema. A malformed document is an internal error, not something a
        signer should see a stack trace for, so reject it here as a crypto failure.
        """
        answers = value.get("answers")
        signature_name = value.get("signature_name")
        signatures = value.get("signatures")
        amendments = value.get("amendments")

        if not isinstance(answers, dict) or not all(
            isinstance(key, str) and isinstance(answer, str)
            for key, answer in answers.items()
        ):
            raise InvalidCiphertext("decrypted waiver answers have an invalid shape")
        if not isinstance(signature_name, str):
            raise InvalidCiphertext("decrypted waiver signature name has an invalid shape")
        if not isinstance(signatures, list) or not all(
            isinstance(item, dict) for item in signatures
        ):
            raise InvalidCiphertext("decrypted waiver signatures have an invalid shape")
        if not isinstance(amendments, list) or not all(
            isinstance(item, dict) for item in amendments
        ):
            raise InvalidCiphertext("decrypted waiver amendments have an invalid shape")

        return cls(
            answers=dict(answers),
            signature_name=signature_name,
            signatures=list(signatures),
            amendments=list(amendments),
        )


def require_master_key() -> bytes:
    """Return the configured 256-bit master key, refusing anything else.

    Accepts the base64 of exactly 32 random bytes. A 32-character human passphrase is
    not 256 bits of entropy, so it is deliberately not accepted as a shorter string.
    """
    encoded = os.getenv(MASTER_KEY_ENV, "").strip()
    if not encoded:
        raise MasterKeyUnavailable(
            f"{MASTER_KEY_ENV} is not set; waiver signatures cannot be encrypted safely"
        )
    try:
        key = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise InvalidMasterKey(
            f"{MASTER_KEY_ENV} must be base64-encoded 32-byte key material"
        ) from exc
    if len(key) != _KEY_BYTES:
        raise InvalidMasterKey(
            f"{MASTER_KEY_ENV} must decode to exactly {_KEY_BYTES} bytes"
        )
    return key


def configuration_problem() -> str | None:
    """A safe, operator-readable description of a missing/invalid key.

    Used by the startup warning. It deliberately never includes the key value.
    """
    try:
        require_master_key()
    except WaiverCryptoError as exc:
        return str(exc)
    return None


def _aad(prefix: str, form_id: int, account_id: int) -> bytes:
    return f"{prefix}:{form_id}:{account_id}".encode("ascii")


def _seal(key: bytes, plaintext: bytes, aad: bytes) -> bytes:
    """AES-GCM encrypt with a fresh random nonce and a versioned outer envelope."""
    nonce = secrets.token_bytes(_NONCE_BYTES)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, aad)
    return _ENVELOPE_VERSION + nonce + ciphertext


def _open(key: bytes, envelope: bytes, aad: bytes) -> bytes:
    """Authenticate and decrypt an envelope created by :func:`_seal`."""
    if not isinstance(envelope, (bytes, bytearray, memoryview)):
        raise InvalidCiphertext("encrypted waiver data is not binary")
    envelope = bytes(envelope)
    header = len(_ENVELOPE_VERSION) + _NONCE_BYTES
    if len(envelope) < header or envelope[: len(_ENVELOPE_VERSION)] != _ENVELOPE_VERSION:
        raise InvalidCiphertext("encrypted waiver data has an unknown or truncated envelope")

    nonce = envelope[len(_ENVELOPE_VERSION) : header]
    ciphertext = envelope[header:]
    try:
        return AESGCM(key).decrypt(nonce, ciphertext, aad)
    except (InvalidTag, ValueError) as exc:
        raise InvalidCiphertext("waiver data failed authentication") from exc


def _copy_answers(answers: dict[str, Any]) -> dict[str, str]:
    return {str(key): str(value) for key, value in (answers or {}).items()}


def _serialise(secrets_value: WaiverSecrets) -> bytes:
    return json.dumps(
        secrets_value.as_dict(),
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def _deserialise(payload: bytes) -> WaiverSecrets:
    try:
        value = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidCiphertext("decrypted waiver payload is not valid JSON") from exc
    if not isinstance(value, dict):
        raise InvalidCiphertext("decrypted waiver payload is not an object")
    return WaiverSecrets.from_dict(value)


def encrypt_new(
    secrets_value: WaiverSecrets, *, form_id: int, account_id: int
) -> tuple[bytes, bytes]:
    """Create a new per-signature DEK and encrypt the payload under it.

    Returns ``(wrapped_data_key, encrypted_payload)``. The plaintext DEK exists only in
    this function's local variables and is never written to the database.
    """
    master_key = require_master_key()
    data_key = secrets.token_bytes(_KEY_BYTES)
    wrapped_key = _seal(
        master_key, data_key, _aad(_KEY_AAD_PREFIX, form_id, account_id)
    )
    encrypted_payload = _seal(
        data_key, _serialise(secrets_value), _aad(_PAYLOAD_AAD_PREFIX, form_id, account_id)
    )
    return wrapped_key, encrypted_payload


def reencrypt(
    wrapped_key: bytes,
    secrets_value: WaiverSecrets,
    *,
    form_id: int,
    account_id: int,
) -> bytes:
    """Encrypt a new payload under the signature's existing DEK.

    Amendments keep the same per-signature key, so one key still maps to one waiver
    signature. A fresh nonce is generated for every write.
    """
    master_key = require_master_key()
    data_key = _open(
        master_key, wrapped_key, _aad(_KEY_AAD_PREFIX, form_id, account_id)
    )
    if len(data_key) != _KEY_BYTES:
        raise InvalidCiphertext("the wrapped waiver data key has the wrong length")
    return _seal(
        data_key, _serialise(secrets_value), _aad(_PAYLOAD_AAD_PREFIX, form_id, account_id)
    )


def decrypt(
    wrapped_key: bytes,
    encrypted_payload: bytes,
    *,
    form_id: int,
    account_id: int,
) -> WaiverSecrets:
    """Unwrap the per-signature DEK, then authenticate and decrypt its payload."""
    master_key = require_master_key()
    data_key = _open(
        master_key, wrapped_key, _aad(_KEY_AAD_PREFIX, form_id, account_id)
    )
    if len(data_key) != _KEY_BYTES:
        raise InvalidCiphertext("the wrapped waiver data key has the wrong length")
    plaintext = _open(
        data_key, encrypted_payload, _aad(_PAYLOAD_AAD_PREFIX, form_id, account_id)
    )
    return _deserialise(plaintext)


def make_secrets(
    *,
    answers: dict[str, Any],
    signature_name: str,
    signatures: list[dict[str, Any]],
    amendments: list[dict[str, Any]],
) -> WaiverSecrets:
    """Build a payload from already-validated domain fields, normalising answer keys."""
    return WaiverSecrets(
        answers=_copy_answers(answers),
        signature_name=signature_name,
        signatures=list(signatures),
        amendments=list(amendments),
    )
