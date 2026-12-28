"""Unit tests for the waiver envelope-encryption primitives.

The tests pin down the properties the database relies on:

* the same signature decrypts to exactly what was put in, but a fresh ciphertext is
  produced every time;
* the plaintext data key is never stored, only a ciphertext that the master key can open;
* authentication rejects a changed byte, another master key, or a payload moved to a
  different form/account;
* configuration mistakes fail closed rather than silently accepting plaintext.
"""

import base64

import pytest

from core import waiver_crypto


def _secrets(*, answers=None, signature_name="Alex Rivera", signatures=None, amendments=None):
    return waiver_crypto.make_secrets(
        answers=answers or {"q_1": "peanut"},
        signature_name=signature_name,
        signatures=signatures
        or [{"id": "signature", "label": "Signature", "name": "Alex Rivera"}],
        amendments=amendments or [],
    )


def test_a_payload_round_trips_through_the_data_key_and_master_key():
    secrets_value = _secrets(
        amendments=[{"answers": {"q_1": "none"}, "signatureName": "Alex Rivera"}]
    )

    wrapped_key, ciphertext = waiver_crypto.encrypt_new(
        secrets_value, form_id=7, account_id=12
    )

    assert waiver_crypto.decrypt(
        wrapped_key, ciphertext, form_id=7, account_id=12
    ) == secrets_value


def test_the_ciphertext_contains_no_plaintext_answers_or_names():
    secrets_value = _secrets(
        answers={"q_1": "peanut allergy"},
        signature_name="Alex Rivera",
        amendments=[{"answers": {"q_1": "none"}, "signatureName": "Alex Rivera"}],
    )

    wrapped_key, ciphertext = waiver_crypto.encrypt_new(
        secrets_value, form_id=7, account_id=12
    )

    for plaintext in (b"peanut", b"Alex Rivera", b"none"):
        assert plaintext not in ciphertext
        assert plaintext not in wrapped_key
    assert len(wrapped_key) == 1 + 12 + 32 + 16
    assert wrapped_key != ciphertext


def test_every_encryption_uses_a_fresh_data_key_and_nonce():
    first = waiver_crypto.encrypt_new(_secrets(), form_id=7, account_id=12)
    second = waiver_crypto.encrypt_new(_secrets(), form_id=7, account_id=12)

    assert first[0] != second[0]
    assert first[1] != second[1]


def test_reencrypting_an_amendment_keeps_the_same_wrapped_key_but_new_ciphertext():
    wrapped, first = waiver_crypto.encrypt_new(_secrets(), form_id=7, account_id=12)
    second = waiver_crypto.reencrypt(
        wrapped, _secrets(answers={"q_1": "none"}), form_id=7, account_id=12
    )

    assert second != first
    assert waiver_crypto.decrypt(wrapped, second, form_id=7, account_id=12).answers == {
        "q_1": "none"
    }


def test_tampering_with_the_ciphertext_is_refused():
    wrapped, ciphertext = waiver_crypto.encrypt_new(_secrets(), form_id=7, account_id=12)
    changed = ciphertext[:-1] + bytes([ciphertext[-1] ^ 0x01])

    with pytest.raises(waiver_crypto.InvalidCiphertext):
        waiver_crypto.decrypt(wrapped, changed, form_id=7, account_id=12)


def test_a_payload_cannot_be_moved_to_another_form_or_account():
    wrapped, ciphertext = waiver_crypto.encrypt_new(_secrets(), form_id=7, account_id=12)

    with pytest.raises(waiver_crypto.InvalidCiphertext):
        waiver_crypto.decrypt(wrapped, ciphertext, form_id=8, account_id=12)
    with pytest.raises(waiver_crypto.InvalidCiphertext):
        waiver_crypto.decrypt(wrapped, ciphertext, form_id=7, account_id=13)


def test_a_different_master_key_cannot_unwrap_the_data_key(monkeypatch):
    wrapped, ciphertext = waiver_crypto.encrypt_new(_secrets(), form_id=7, account_id=12)
    monkeypatch.setenv(
        waiver_crypto.MASTER_KEY_ENV,
        base64.b64encode(b"a different 32-byte master key!!").decode("ascii"),
    )

    with pytest.raises(waiver_crypto.InvalidCiphertext):
        waiver_crypto.decrypt(wrapped, ciphertext, form_id=7, account_id=12)


def test_a_missing_master_key_is_never_silently_treated_as_plaintext(monkeypatch):
    monkeypatch.delenv(waiver_crypto.MASTER_KEY_ENV, raising=False)

    assert waiver_crypto.configuration_problem() is not None
    with pytest.raises(waiver_crypto.MasterKeyUnavailable):
        waiver_crypto.encrypt_new(_secrets(), form_id=7, account_id=12)


@pytest.mark.parametrize(
    "value",
    [
        "not base64!",
        base64.b64encode(b"too short").decode("ascii"),
        base64.b64encode(b"x" * 31).decode("ascii"),
        base64.b64encode(b"x" * 33).decode("ascii"),
    ],
)
def test_the_master_key_must_be_exactly_32_bytes_of_base64(monkeypatch, value):
    """32 bits is not enough; this is 256 bits, and anything shorter is refused."""
    monkeypatch.setenv(waiver_crypto.MASTER_KEY_ENV, value)

    with pytest.raises(waiver_crypto.InvalidMasterKey):
        waiver_crypto.require_master_key()
