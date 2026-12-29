"""Unit tests for the waiver domain (core.domain.waivers).

The rules worth pinning down, all of which are easy to get subtly wrong:

* a question id is minted once and never regenerated, because answers are keyed by it;
* editing only the title/description/audience/due date is not a new version;
* a structural edit with signatures needs the signer count, and changes nothing without it;
* signing upserts - ``signed_at`` stays the first signature, the previous answers move to
  ``amendments``, and the submission is never silently rewritten;
* a form outside your audience is indistinguishable from one that does not exist.

Run with::

    cd Backend && .venv/bin/python -m pytest tests/waivers/test_domain.py -v
"""

import pytest

import core.audit
from core.domain import waivers
from core.domain.errors import (
    WaiverAnswerInvalid,
    WaiverConfirmationMismatch,
    WaiverHasSignatures,
    WaiverNotFound,
    WaiverQuestionInvalid,
    WaiverSignatureNotFound,
)
from crud.database_schema import WaiverForm, WaiverSignature
from schemas.request_models import WaiverFormInput, WaiverFormUpdate

QUESTIONS = [
    {"label": "Emergency contact", "type": "short", "required": True},
    {"label": "Allergies", "type": "long", "required": False},
]


def _create(
    db, *, audience="delegate", questions=None, due=None, title="Medical release", agreement=""
):
    return waivers.create_form(
        db,
        WaiverFormInput(
            title=title,
            description="Private.",
            agreement=agreement,
            audience=audience,
            dueAt=due,
            questions=questions or QUESTIONS,
        ),
        actor="admin:1",
    )


def _ids(form):
    return {question.label: question.id for question in form.questions}


def _sign(db, form_id, account_id, role="delegate", *, name="Alex Rivera", answers=None):
    return waivers.sign_waiver(
        db,
        form_id,
        account_id,
        role,
        signature_name=name,
        answers=answers or {},
        actor="delegate:1",
    )


def _full_answers(form, **overrides):
    answers = {question.id: question.label for question in form.questions}
    answers.update(overrides)
    return answers


# --------------------------------------------------------------------------- creating


def test_a_new_form_is_version_one_with_a_snapshot_of_its_questions(db):
    form = _create(db, due="2026-12-05")

    assert form.version == 1
    assert form.dueAt == "2026-12-05"
    assert [version.label for version in form.versions] == ["v1"]
    assert form.versions[0].title == "Medical release"
    assert form.versions[0].isCurrent is True
    assert [question.label for question in form.versions[0].questions] == [
        "Emergency contact",
        "Allergies",
    ]
    # Ids are minted server-side and stable; answers will be keyed by them.
    ids = [question.id for question in form.questions]
    assert all(ids) and len(set(ids)) == len(ids)


def test_the_agreement_is_stored_and_returned_with_the_form(db):
    form = _create(db, agreement="I confirm the information above is accurate.")

    assert form.agreement == "I confirm the information above is accurate."
    signing = waivers.get_form_for_signing(db, form.id, "delegate")
    assert signing.agreement == "I confirm the information above is accurate."


def test_editing_the_agreement_creates_a_version_and_needs_the_count(db, delegate):
    form = _create(db, agreement="Old wording.")
    _sign(db, form.id, delegate.account_id, answers=_full_answers(form))
    questions = [
        {"id": q.id, "label": q.label, "type": q.type, "required": q.required}
        for q in form.questions
    ]

    with pytest.raises(WaiverConfirmationMismatch):
        waivers.update_form(
            db,
            form.id,
            WaiverFormUpdate(
                title=form.title,
                description=form.description,
                agreement="New wording.",
                audience=form.audience,
                dueAt=None,
                questions=questions,
            ),
            actor="admin:1",
        )

    updated = waivers.update_form(
        db,
        form.id,
        WaiverFormUpdate(
            title=form.title,
            description=form.description,
            agreement="New wording.",
            audience=form.audience,
            dueAt=None,
            questions=questions,
            confirmSigned=1,
        ),
        actor="admin:1",
    )

    assert updated.agreement == "New wording."
    assert updated.version == 2
    # The snapshot keeps the text people actually signed.
    assert updated.versions[0].agreement == "Old wording."
    assert updated.versions[1].agreement == "New wording."


def test_moving_the_deadline_is_not_a_version(db):
    """A deadline is scheduling, not consent - extending it must not look like a change."""
    form = _create(db, due="2026-12-01")

    updated = waivers.update_form(
        db,
        form.id,
        WaiverFormUpdate(
            title=form.title,
            description=form.description,
            agreement=form.agreement,
            audience=form.audience,
            dueAt="2026-12-20",
            questions=[{"id": q.id, "label": q.label, "type": q.type, "required": q.required}
                       for q in form.questions],
        ),
        actor="admin:1",
    )

    assert updated.version == 1
    assert updated.dueAt == "2026-12-20"


def test_a_blank_question_is_refused(db):
    with pytest.raises(WaiverQuestionInvalid) as caught:
        _create(db, questions=[{"label": "   ", "type": "short"}])

    assert caught.value.message == "Question 1 has no text."


def test_duplicate_question_ids_are_refused(db):
    with pytest.raises(WaiverQuestionInvalid) as caught:
        _create(
            db,
            questions=[
                {"id": "q_same", "label": "One", "type": "short"},
                {"id": "q_same", "label": "Two", "type": "short"},
            ],
        )

    assert "unique" in caught.value.message


def _update(db, form, *, questions, title=None, confirm=None):
    return waivers.update_form(
        db,
        form.id,
        WaiverFormUpdate(
            title=title or form.title,
            description=form.description,
            audience=form.audience,
            dueAt=None,
            questions=questions,
            confirmSigned=confirm,
        ),
        actor="admin:1",
    )


def test_editing_the_title_creates_a_version(db, delegate):
    """Any change to what a signer reads is a new version, wording included."""
    form = _create(db)
    _sign(db, form.id, delegate.account_id, answers=_full_answers(form))
    questions = [
        {"id": q.id, "label": q.label, "type": q.type, "required": q.required}
        for q in form.questions
    ]

    with pytest.raises(WaiverConfirmationMismatch):
        _update(db, form, title="Medical release (2026)", questions=questions)

    updated = _update(db, form, title="Medical release (2026)", questions=questions, confirm=1)

    assert updated.version == 2
    assert [version.label for version in updated.versions] == ["v1", "v2"]
    assert updated.versions[1].title == "Medical release (2026)"
    assert updated.versions[0].title == "Medical release"
    assert updated.signatureCount == 1


def test_editing_the_description_creates_a_version(db):
    form = _create(db)
    questions = [
        {"id": q.id, "label": q.label, "type": q.type, "required": q.required}
        for q in form.questions
    ]

    updated = waivers.update_form(
        db,
        form.id,
        WaiverFormUpdate(
            title=form.title,
            description="A different explanation.",
            agreement=form.agreement,
            audience=form.audience,
            dueAt=None,
            questions=questions,
        ),
        actor="admin:1",
    )

    assert updated.version == 2
    assert updated.versions[1].description == "A different explanation."


def test_a_structural_edit_with_signatures_needs_the_signer_count(db, delegate):
    form = _create(db)
    _sign(db, form.id, delegate.account_id, answers=_full_answers(form))
    tricky = [
        {"id": q.id, "label": q.label, "type": q.type, "required": q.required}
        for q in form.questions
    ] + [{"label": "Insurance provider", "type": "short", "required": False}]

    with pytest.raises(WaiverConfirmationMismatch) as caught:
        _update(db, form, questions=tricky)

    assert caught.value.signer_count == 1
    # Nothing changed: no version bump, no extra question.
    db.expire_all()
    stored = db.get(WaiverForm, form.id)
    assert stored.version == 1
    assert len(stored.questions) == 2


def test_a_structural_edit_with_the_count_is_accepted_and_bumps_the_version(db, delegate):
    form = _create(db)
    _sign(db, form.id, delegate.account_id, answers=_full_answers(form))
    slightly_different = [
        {"id": q.id, "label": q.label, "type": q.type, "required": q.required}
        for q in form.questions
    ] + [{"label": "Insurance provider", "type": "short", "required": False}]

    updated = _update(db, form, questions=slightly_different, confirm=1)

    assert updated.version == 2
    assert [version.label for version in updated.versions] == ["v1", "v2"]
    assert updated.versions[1].isCurrent is True
    assert len(updated.questions) == 3


def test_a_structural_edit_without_signatures_needs_no_confirmation(db):
    form = _create(db)

    updated = _update(
        db, form, questions=[{"label": "Only question", "type": "short"}]
    )

    assert updated.version == 2


# --------------------------------------------------------------------------- signing


def test_signing_stores_the_answers_by_question_id_and_the_form_version(db, delegate):
    form = _create(db)
    ids = _ids(form)

    result = _sign(
        db,
        form.id,
        delegate.account_id,
        answers={ids["Emergency contact"]: "Dana", ids["Allergies"]: "peanut"},
    )

    assert result.resubmitted is False
    stored = waivers.get_my_signature(db, form.id, delegate.account_id)
    assert stored.answers == {
        ids["Emergency contact"]: "Dana",
        ids["Allergies"]: "peanut",
    }
    assert stored.formVersion == 1
    assert stored.signatureName == "Alex Rivera"
    assert stored.amendedAt is None


def test_resubmitting_keeps_the_first_time_and_records_an_amendment(db, delegate):
    form = _create(db)
    ids = _ids(form)
    first = _sign(
        db,
        form.id,
        delegate.account_id,
        answers={ids["Emergency contact"]: "Dana", ids["Allergies"]: "peanut"},
    )
    second = _sign(
        db,
        form.id,
        delegate.account_id,
        name="Alex Rivera",
        answers={ids["Emergency contact"]: "Dana", ids["Allergies"]: "none"},
    )

    assert second.resubmitted is True
    assert second.signedAt == first.signedAt
    assert second.amendedAt is not None

    stored = waivers.get_my_signature(db, form.id, delegate.account_id)
    assert stored.answers[ids["Allergies"]] == "none"
    assert len(stored.amendments) == 1
    assert stored.amendments[0]["answers"][ids["Allergies"]] == "peanut"
    assert stored.amendments[0]["signatureName"] == "Alex Rivera"


def test_amendments_are_capped(db, delegate):
    form = _create(db)
    answers = _full_answers(form)
    for index in range(waivers.MAX_AMENDMENTS + 3):
        _sign(db, form.id, delegate.account_id, answers=answers, name=f"Name {index}")

    stored = waivers.get_my_signature(db, form.id, delegate.account_id)
    assert len(stored.amendments) == waivers.MAX_AMENDMENTS


def test_a_missing_required_answer_is_refused_with_its_label(db, delegate):
    form = _create(db)
    ids = _ids(form)

    with pytest.raises(WaiverAnswerInvalid) as caught:
        _sign(db, form.id, delegate.account_id,
              answers={ids["Allergies"]: "none"})  # the required one is missing

    assert "Emergency contact" in caught.value.message
    assert db.query(WaiverSignature).count() == 0


def test_an_unknown_question_id_is_refused(db, delegate):
    form = _create(db)

    with pytest.raises(WaiverAnswerInvalid) as caught:
        _sign(db, form.id, delegate.account_id,
              answers={**_full_answers(form), "q_nope": "x"})

    assert "q_nope" in caught.value.message


def test_an_over_long_short_answer_is_refused(db, delegate):
    form = _create(db)
    ids = _ids(form)

    with pytest.raises(WaiverAnswerInvalid):
        _sign(
            db,
            form.id,
            delegate.account_id,
            answers={
                ids["Emergency contact"]: "x" * (waivers.SHORT_MAX + 1),
                ids["Allergies"]: "",
            },
        )


def test_a_blank_signature_name_is_refused(db, delegate):
    form = _create(db)

    with pytest.raises(WaiverAnswerInvalid):
        _sign(db, form.id, delegate.account_id, name="   ", answers=_full_answers(form))


def test_an_archived_form_cannot_be_signed(db, delegate):
    form = _create(db)
    waivers.set_active(db, form.id, False, actor="admin:1")

    with pytest.raises(WaiverNotFound):
        _sign(db, form.id, delegate.account_id, answers=_full_answers(form))


# --------------------------------------------------------------------------- audience


def test_a_form_for_another_audience_is_not_found(db, delegate, advisor):
    form = _create(db, audience="advisor")

    with pytest.raises(WaiverNotFound):
        waivers.get_form_for_signing(db, form.id, "delegate")
    with pytest.raises(WaiverNotFound):
        _sign(db, form.id, delegate.account_id, answers=_full_answers(form))

    # The advisor sees it and can sign it.
    assert waivers.get_form_for_signing(db, form.id, "advisor").id == form.id
    assert _sign(db, form.id, advisor.id, "advisor",
                 answers=_full_answers(form)).resubmitted is False


def test_a_both_form_is_visible_to_each_role(db):
    form = _create(db, audience="both")

    assert waivers.list_my_waivers(db, 1, "delegate")[0].id == form.id
    assert waivers.list_my_waivers(db, 2, "advisor")[0].id == form.id


def test_the_list_carries_status_and_never_answers(db, delegate):
    form = _create(db)
    ids = _ids(form)

    pending = waivers.list_my_waivers(db, delegate.account_id, "delegate")[0]
    assert (pending.status, pending.signedAt, pending.dueAt) == ("pending", None, None)
    assert not hasattr(pending, "answers")

    _sign(db, form.id, delegate.account_id, answers=_full_answers(form))
    signed = waivers.list_my_waivers(db, delegate.account_id, "delegate")[0]
    assert signed.status == "signed" and signed.signedAt


def test_an_archived_form_disappears_from_the_list(db, delegate):
    form = _create(db)
    waivers.set_active(db, form.id, False, actor="admin:1")

    assert waivers.list_my_waivers(db, delegate.account_id, "delegate") == []


# --------------------------------------------------------------------------- reading back


def test_the_signature_can_be_read_back_or_reports_missing(db, delegate):
    form = _create(db)
    _sign(db, form.id, delegate.account_id, answers=_full_answers(form))

    stored = waivers.get_my_signature(db, form.id, delegate.account_id)
    assert stored.signatureName == "Alex Rivera"
    assert len(stored.answers) == 2

    with pytest.raises(WaiverSignatureNotFound):
        waivers.get_my_signature(db, form.id, 999999)


# --------------------------------------------------------------------------- admin views


def test_the_signature_list_is_sorted_by_school_with_advisors_first(db, delegate, advisor, school):
    form = _create(db, audience="both")
    _sign(db, form.id, delegate.account_id, answers=_full_answers(form))
    _sign(db, form.id, advisor.id, "advisor",
          name="Dana Whitlock", answers=_full_answers(form))

    rows = waivers.list_signatures(db)

    assert [row.role for row in rows] == ["advisor", "delegate"]
    assert {row.school for row in rows} == {school.school_name}
    assert rows[0].signatureName == "Dana Whitlock"
    assert rows[1].signatureName == "Alex Rivera"
    assert not hasattr(rows[0], "answers")


def test_the_admin_form_detail_counts_signatures_per_version(db, delegate):
    form = _create(db)
    _sign(db, form.id, delegate.account_id, answers=_full_answers(form))
    waivers.update_form(
        db,
        form.id,
        WaiverFormUpdate(
            title=form.title,
            description=form.description,
            audience=form.audience,
            dueAt=None,
            questions=[{"label": "Only question", "type": "short", "required": False}],
            confirmSigned=1,
        ),
        actor="admin:1",
    )

    detail = waivers.get_form_detail(db, form.id)

    assert detail.version == 2
    assert detail.signedVersions == {"1": 1}


def test_the_signature_detail_carries_every_version(db, delegate):
    form = _create(db)
    _sign(db, form.id, delegate.account_id, answers=_full_answers(form))
    waivers.update_form(
        db,
        form.id,
        WaiverFormUpdate(
            title=form.title,
            description=form.description,
            audience=form.audience,
            dueAt=None,
            questions=[{"label": "Only question", "type": "short", "required": False}],
            confirmSigned=1,
        ),
        actor="admin:1",
    )
    signature_id = db.query(WaiverSignature).one().id

    detail = waivers.get_signature_detail(db, signature_id)

    assert [version.label for version in detail.versions] == ["v1", "v2"]
    assert detail.versions[1].isCurrent is True
    assert detail.signature.formVersion == 1  # signed before the edit


def test_deleting_a_signature_lets_the_person_sign_again(db, delegate):
    form = _create(db)
    _sign(db, form.id, delegate.account_id, answers=_full_answers(form))
    signature_id = db.query(WaiverSignature).one().id

    waivers.delete_signature(db, signature_id, actor="admin:1")

    assert waivers.list_my_waivers(db, delegate.account_id, "delegate")[0].status == "pending"
    assert _sign(db, form.id, delegate.account_id,
                 answers=_full_answers(form)).resubmitted is False

    with pytest.raises(WaiverSignatureNotFound):
        waivers.delete_signature(db, 999999, actor="admin:1")


# --------------------------------------------------------------------------- deleting forms


def test_deleting_a_signed_form_is_refused(db, delegate):
    form = _create(db)
    _sign(db, form.id, delegate.account_id, answers=_full_answers(form))

    with pytest.raises(WaiverHasSignatures) as caught:
        waivers.delete_form(db, form.id, actor="admin:1")

    assert caught.value.signer_count == 1


def test_deleting_an_unsigned_form_removes_it(db):
    form = _create(db)

    waivers.delete_form(db, form.id, actor="admin:1")

    assert db.get(WaiverForm, form.id) is None


# --------------------------------------------------------------------------- audit


def test_signing_and_amending_reach_the_business_log(db, delegate):
    form = _create(db)
    before = core.audit.read("business")

    _sign(db, form.id, delegate.account_id, answers=_full_answers(form))
    _sign(db, form.id, delegate.account_id, answers=_full_answers(form))

    written = core.audit.read("business")[len(before):]
    assert "waiver.signed" in written
    assert "waiver.amended" in written


# ----------------------------------------------------------------- multi-signature forms


def test_signature_slots_default_to_one_signature_line(db):
    form = _create(db)

    assert [s.label for s in form.signatures] == ["Signature"]


def test_a_form_can_have_multiple_labelled_signatures(db, delegate):
    form = waivers.create_form(
        db,
        WaiverFormInput(
            title="Permission slip",
            description="",
            audience="delegate",
            signatures=[
                {"label": "Parent signature"},
                {"label": "Student signature"},
            ],
            questions=QUESTIONS,
        ),
        actor="admin:1",
    )
    slots = {slot.label: slot.id for slot in form.signatures}

    result = waivers.sign_waiver(
        db,
        form.id,
        delegate.account_id,
        "delegate",
        signatures={
            slots["Parent signature"]: "Dana Rivera",
            slots["Student signature"]: "Alex Rivera",
        },
        answers=_full_answers(form),
        actor="delegate:1",
    )

    assert result.resubmitted is False
    stored = waivers.get_my_signature(db, form.id, delegate.account_id)
    assert [(s.label, s.name) for s in stored.signatures] == [
        ("Parent signature", "Dana Rivera"),
        ("Student signature", "Alex Rivera"),
    ]
    assert stored.signatureName == "Dana Rivera"


def test_every_signature_line_is_required(db, delegate):
    form = waivers.create_form(
        db,
        WaiverFormInput(
            title="Permission slip",
            description="",
            audience="delegate",
            signatures=[{"label": "Parent signature"}, {"label": "Student signature"}],
            questions=QUESTIONS,
        ),
        actor="admin:1",
    )

    with pytest.raises(WaiverAnswerInvalid, match="Student signature"):
        waivers.sign_waiver(
            db,
            form.id,
            delegate.account_id,
            "delegate",
            signatures={form.signatures[0].id: "Dana Rivera"},
            answers=_full_answers(form),
            actor="delegate:1",
        )


def test_changing_signature_labels_creates_a_version_and_needs_the_count(db, delegate):
    form = waivers.create_form(
        db,
        WaiverFormInput(
            title="Permission slip",
            description="",
            audience="delegate",
            signatures=[{"label": "Parent signature"}],
            questions=QUESTIONS,
        ),
        actor="admin:1",
    )
    _sign(db, form.id, delegate.account_id, answers=_full_answers(form))

    def update(label, confirm=None):
        return waivers.update_form(
            db,
            form.id,
            WaiverFormUpdate(
                title=form.title,
                description="",
                audience="delegate",
                questions=QUESTIONS,
                signatures=[{"id": form.signatures[0].id, "label": label}],
                confirmSigned=confirm,
            ),
            actor="admin:1",
        )

    with pytest.raises(WaiverConfirmationMismatch):
        update("Guardian signature")
    updated = update("Guardian signature", confirm=1)
    assert updated.version == 2
    assert updated.signatures[0].label == "Guardian signature"
    # The stored signature keeps the label it was signed under.
    stored = waivers.get_my_signature(db, form.id, delegate.account_id)
    assert stored.signatures[0].label == "Parent signature"
