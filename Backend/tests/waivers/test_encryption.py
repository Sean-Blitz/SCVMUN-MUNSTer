"""Encryption at rest for signed waivers.

The API tests already prove the answers come back after signing. These pin down the
storage side: the database contains ciphertext and a wrapped per-signature key, never the
answers/names; amendment keeps that key; and missing or bad key material fails closed
instead of falling back to plaintext.
"""

import base64

import pytest

from core.domain import waivers
from core.domain.errors import WaiverEncryptionUnavailable, WaiverSignatureUnreadable
from crud.database_schema import WaiverSignature
from schemas.request_models import WaiverFormInput

QUESTIONS = [
    {"label": "Emergency contact", "type": "short", "required": True},
    {"label": "Allergies", "type": "long", "required": False},
]


def _create(db):
    return waivers.create_form(
        db,
        WaiverFormInput(
            title="Medical release",
            description="Private.",
            audience="delegate",
            questions=QUESTIONS,
        ),
        actor="admin:1",
    )


def _ids(form):
    return {question.label: question.id for question in form.questions}


def _answers(form):
    ids = _ids(form)
    return {ids["Emergency contact"]: "Dana Rivera", ids["Allergies"]: "peanut"}


def _sign(db, form, account_id, *, name="Alex Rivera", answers=None):
    return waivers.sign_waiver(
        db,
        form.id,
        account_id,
        "delegate",
        signature_name=name,
        answers=answers if answers is not None else _answers(form),
        actor="delegate:1",
    )


def test_the_database_has_no_plaintext_waiver_columns():
    assert {
        "answers",
        "signature_name",
        "signatures",
        "amendments",
    }.isdisjoint(WaiverSignature.__table__.columns.keys())
    assert {"wrapped_data_key", "encrypted_payload"} <= set(
        WaiverSignature.__table__.columns.keys()
    )


def test_signing_stores_only_ciphertext_and_a_wrapped_key(db, delegate):
    form = _create(db)
    _sign(db, form, delegate.account_id)

    row = db.query(WaiverSignature).one()

    for plaintext in (b"peanut", b"Dana Rivera", b"Alex Rivera"):
        assert plaintext not in row.encrypted_payload
        assert plaintext not in row.wrapped_data_key
    assert len(row.wrapped_data_key) == 1 + 12 + 32 + 16

    stored = waivers.get_my_signature(db, form.id, delegate.account_id)
    assert stored.signatureName == "Alex Rivera"
    assert stored.answers[_ids(form)["Allergies"]] == "peanut"


def test_an_amendment_keeps_its_key_and_replaces_the_ciphertext(db, delegate):
    form = _create(db)
    _sign(db, form, delegate.account_id)
    before = db.query(WaiverSignature).one()
    key_before = before.wrapped_data_key
    ciphertext_before = before.encrypted_payload

    second = {**_answers(form), _ids(form)["Allergies"]: "none"}
    _sign(db, form, delegate.account_id, answers=second)
    db.expire_all()
    after = db.query(WaiverSignature).one()

    assert after.wrapped_data_key == key_before
    assert after.encrypted_payload != ciphertext_before
    stored = waivers.get_my_signature(db, form.id, delegate.account_id)
    assert stored.answers[_ids(form)["Allergies"]] == "none"
    assert stored.amendments[0]["answers"][_ids(form)["Allergies"]] == "peanut"


def test_each_signature_gets_its_own_data_key(db, delegate, factory):
    other = factory.account(role="delegate", name="Other Delegate")
    form = _create(db)
    _sign(db, form, delegate.account_id)
    _sign(db, form, other.id)

    keys = {row.wrapped_data_key for row in db.query(WaiverSignature).all()}
    assert len(keys) == 2


def test_a_changed_wrapped_key_is_refused(db, delegate):
    form = _create(db)
    _sign(db, form, delegate.account_id)
    row = db.query(WaiverSignature).one()
    row.wrapped_data_key = row.wrapped_data_key[:-1] + bytes(
        [row.wrapped_data_key[-1] ^ 0x01]
    )
    db.commit()

    with pytest.raises(WaiverSignatureUnreadable):
        waivers.get_my_signature(db, form.id, delegate.account_id)


def test_a_different_master_key_makes_stored_waivers_unreadable(db, delegate, monkeypatch):
    form = _create(db)
    _sign(db, form, delegate.account_id)
    monkeypatch.setenv(
        "WAIVER_MASTER_KEY",
        base64.b64encode(b"another 32-byte master key value").decode("ascii"),
    )

    with pytest.raises(WaiverSignatureUnreadable):
        waivers.get_my_signature(db, form.id, delegate.account_id)


def test_signing_refuses_to_store_plaintext_without_a_master_key(db, delegate, monkeypatch):
    form = _create(db)
    monkeypatch.delenv("WAIVER_MASTER_KEY", raising=False)

    with pytest.raises(WaiverEncryptionUnavailable):
        _sign(db, form, delegate.account_id)
    assert db.query(WaiverSignature).count() == 0


def test_the_signing_endpoint_returns_503_without_a_master_key(
    client, delegate_headers, db, monkeypatch
):
    form = _create(db)
    monkeypatch.delenv("WAIVER_MASTER_KEY", raising=False)

    response = client.post(
        f"/api/waivers/{form.id}/sign",
        json={"signatureName": "Alex Rivera", "answers": _answers(form)},
        headers=delegate_headers,
    )

    assert response.status_code == 503
    assert response.json() == {"message": "Waiver encryption is not configured."}
    assert db.query(WaiverSignature).count() == 0


def test_a_damaged_signature_returns_500_without_returning_old_answers(
    client, delegate_headers, db
):
    form = _create(db)
    assert (
        client.post(
            f"/api/waivers/{form.id}/sign",
            json={"signatureName": "Alex Rivera", "answers": _answers(form)},
            headers=delegate_headers,
        ).status_code
        == 200
    )
    row = db.query(WaiverSignature).one()
    row.encrypted_payload = row.encrypted_payload[:-1] + bytes(
        [row.encrypted_payload[-1] ^ 0x01]
    )
    db.commit()

    response = client.get(
        f"/api/waivers/{form.id}/signature", headers=delegate_headers
    )

    assert response.status_code == 500
    assert response.json() == {"message": "That waiver signature could not be read."}
    assert "peanut" not in response.text
    assert "Dana Rivera" not in response.text
