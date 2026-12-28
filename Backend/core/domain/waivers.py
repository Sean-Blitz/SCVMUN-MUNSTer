"""Waiver forms: the definitions an admin writes, and the signatures people give.

Two ideas carry the whole module.

**A form is data.** `questions` is one JSONB array and `versions` is the history of that
array. A question id is generated once and never regenerated, because answers are keyed by
it - regenerating would orphan every stored answer.

**A signature is a snapshot.** It stores the answers, the typed name, the form version at
the time, and an append-only `amendments` list. Resubmitting updates the row instead of
adding a second one, so `signed_at` is always the first signature.

That snapshot is encrypted at rest by `core.waiver_crypto`: the database holds one opaque
payload and the wrapped per-signature data key, never the answers or the typed names in
plaintext. These functions work with the decrypted view and re-encrypt on every write.

Nothing here edits a signature on somebody's behalf: an admin can delete one (so the person
can sign again), but never write answers into it.
"""

import secrets
from datetime import date, datetime, timezone

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

import core.audit
import core.waiver_crypto
from core.domain.errors import (
    WaiverAnswerInvalid,
    WaiverConfirmationMismatch,
    WaiverEncryptionUnavailable,
    WaiverHasSignatures,
    WaiverNotFound,
    WaiverQuestionInvalid,
    WaiverSignatureUnreadable,
    WaiverSignatureNotFound,
)
from crud.database_schema import (
    Account,
    Delegates,
    School,
    WaiverForm,
    WaiverSignature,
)
from crud.db import utcnow
from schemas.request_models import WaiverFormInput, WaiverFormUpdate
from schemas.response_models import (
    WaiverFormDetail,
    WaiverFormSummary,
    WaiverFormView,
    WaiverListItem,
    WaiverQuestion,
    WaiverSignatureDetail,
    WaiverSignatureRow,
    WaiverSignatureSlot,
    WaiverSignatureValue,
    WaiverSignatureView,
    WaiverSignResponse,
    WaiverVersion,
)

AUDIENCES = ("delegate", "advisor", "both")
QUESTION_TYPES = ("short", "long")
MAX_QUESTIONS = 30
MAX_SIGNATURES = 10
SIGNATURE_DEFAULT = [{"id": "signature", "label": "Signature"}]
SHORT_MAX = 2000
LONG_MAX = 20000
MAX_AMENDMENTS = 10


# --- small helpers ---------------------------------------------------------------------


def _iso(moment) -> str:
    """A naive-UTC column value as an ISO string that says so."""
    return moment.replace(tzinfo=timezone.utc).isoformat(timespec="seconds")


def _date_text(value: date | None) -> str | None:
    return value.isoformat() if value else None


def _today() -> date:
    """The server's UTC date. Clients should prefer `dueAt` for display: a form due today
    is not overdue, and "today" is a local question."""
    return datetime.now(timezone.utc).date()


def _is_overdue(due_at: date | None) -> bool:
    return due_at is not None and due_at < _today()


def _matches_audience(audience: str, role: str) -> bool:
    return audience == "both" or audience == role


def _question_payload(questions) -> list[dict]:
    return [
        {
            "id": str(item.get("id")),
            "label": str(item.get("label")),
            "type": str(item.get("type")),
            "required": bool(item.get("required")),
        }
        for item in (questions or [])
    ]


def _signature_slots(value) -> list[dict]:
    """Stored slots, or the original single line for forms created before multiple signatures."""
    rows = value.get("signatures") if isinstance(value, dict) else getattr(value, "signature_slots", None)
    if not rows:
        return list(SIGNATURE_DEFAULT)
    return [{"id": str(row.get("id")), "label": str(row.get("label"))} for row in rows]


def _clean_signature_slots(items) -> list[dict]:
    """Validate signature lines; ids are kept on edit and minted when missing."""
    if not items:
        return list(SIGNATURE_DEFAULT)
    if len(items) > MAX_SIGNATURES:
        raise WaiverQuestionInvalid(f"A form can hold at most {MAX_SIGNATURES} signatures.")
    cleaned: list[dict] = []
    seen: set[str] = set()
    for index, item in enumerate(items, start=1):
        label = (item.label or "").strip()
        if not label:
            raise WaiverQuestionInvalid(f"Signature {index} has no label.")
        if len(label) > 120:
            raise WaiverQuestionInvalid(f"Signature {index}'s label is too long.")
        slot_id = (item.id or "").strip() or f"sig_{secrets.token_hex(4)}"
        if slot_id in seen:
            raise WaiverQuestionInvalid(f"Signature ids must be unique; {slot_id!r} repeats.")
        seen.add(slot_id)
        cleaned.append({"id": slot_id, "label": label})
    return cleaned


def _slot_models(slots) -> list[WaiverSignatureSlot]:
    return [WaiverSignatureSlot(**row) for row in _signature_slots({"signatures": slots})]


def _signature_values(
    secrets_value: core.waiver_crypto.WaiverSecrets, slots
) -> list[WaiverSignatureValue]:
    """The typed names for each slot, with labels as they were when signed."""
    stored = secrets_value.signatures or []
    if stored:
        return [
            WaiverSignatureValue(
                id=str(row.get("id")),
                label=str(row.get("label", "Signature")),
                name=str(row.get("name", "")),
            )
            for row in stored
        ]
    # Older single-signature rows: attach the existing name to the first current slot.
    first = _signature_slots({"signatures": slots})[0]
    return [
        WaiverSignatureValue(
            id=first["id"],
            label=first["label"],
            name=secrets_value.signature_name,
        )
    ]


def _questions_out(questions) -> list[WaiverQuestion]:
    return [WaiverQuestion(**_question_payload([item])[0]) for item in (questions or [])]


def _versions_out(form: WaiverForm) -> list[WaiverVersion]:
    return [
        WaiverVersion(
            version=int(item.get("version", 1)),
            label=str(item.get("label", "v1")),
            savedAt=str(item.get("savedAt", "")),
            title=str(item.get("title", "")),
            description=str(item.get("description", "")),
            agreement=str(item.get("agreement", "")),
            signatures=_slot_models(item.get("signatures") or SIGNATURE_DEFAULT),
            questions=_questions_out(item.get("questions")),
            isCurrent=int(item.get("version", 1)) == form.version,
        )
        for item in (form.versions or [])
    ]


def _content(value, slots=None) -> list:
    """Everything a signer reads, so any change to it is a new version.

    Title, description, the agreement wording and the signature labels count: a signer could
    reasonably say they agreed to the text they were shown. `due_at` is deliberately absent -
    moving a deadline does not change what anyone consented to, and treating it as a version
    would make every extension look like a content change.
    """
    # The form row holds dicts (JSONB); the request model holds objects. One shape for both.
    questions = []
    for item in value.questions or []:
        if isinstance(item, dict):
            questions.append([item.get("id"), item.get("type"), bool(item.get("required")), item.get("label")])
        else:
            questions.append([item.id, item.type, bool(item.required), item.label])

    slot_rows = slots if slots is not None else _signature_slots(value)
    return [
        (value.title or "").strip(),
        value.description or "",
        value.agreement or "",
        value.audience,
        questions,
        [[row["id"], row["label"]] for row in _signature_slots({"signatures": slot_rows})],
    ]


def _clean_questions(items) -> list[dict]:
    """Validate and normalise the question array. Ids are kept when sent, minted when not."""
    if not items:
        raise WaiverQuestionInvalid("A form needs at least one question.")
    if len(items) > MAX_QUESTIONS:
        raise WaiverQuestionInvalid(f"A form can hold at most {MAX_QUESTIONS} questions.")

    cleaned: list[dict] = []
    seen: set[str] = set()
    for index, item in enumerate(items, start=1):
        label = (item.label or "").strip()
        if not label:
            raise WaiverQuestionInvalid(f"Question {index} has no text.")
        if item.type not in QUESTION_TYPES:
            raise WaiverQuestionInvalid(
                f"Question {index} must be 'short' or 'long', not {item.type!r}."
            )
        question_id = (item.id or "").strip() or f"q_{secrets.token_hex(4)}"
        if question_id in seen:
            raise WaiverQuestionInvalid(f"Question ids must be unique; {question_id!r} repeats.")
        seen.add(question_id)
        cleaned.append(
            {"id": question_id, "label": label, "type": item.type, "required": bool(item.required)}
        )
    return cleaned


def _clean_answers(questions, raw: dict) -> dict[str, str]:
    """Keep only declared questions; enforce required and the length caps."""
    declared = {item["id"]: item for item in _question_payload(questions)}
    unknown = sorted(set(raw) - set(declared))
    if unknown:
        raise WaiverAnswerInvalid(f"Unknown question id: {', '.join(unknown)}.")

    answers: dict[str, str] = {}
    missing: list[str] = []
    for question_id, question in declared.items():
        value = raw.get(question_id, "")
        text = "" if value is None else str(value)
        if question["required"] and not text.strip():
            missing.append(question["label"])
            continue
        limit = LONG_MAX if question["type"] == "long" else SHORT_MAX
        if len(text) > limit:
            raise WaiverAnswerInvalid(
                f"“{question['label']}” is longer than {limit} characters."
            )
        answers[question_id] = text

    if missing:
        raise WaiverAnswerInvalid(f"Answer required: {', '.join(missing)}.")
    return answers


def _signature_count(db: Session, form_id: int) -> int:
    return db.scalar(
        select(func.count()).select_from(WaiverSignature).where(
            WaiverSignature.form_id == form_id
        )
    ) or 0


def _form_or_404(db: Session, form_id: int) -> WaiverForm:
    form = db.get(WaiverForm, form_id)
    if form is None:
        raise WaiverNotFound()
    return form


def _crypto_error(exc: core.waiver_crypto.WaiverCryptoError) -> None:
    """Translate a crypto failure into the public domain failure.

    Missing or malformed deployment configuration is unavailable, not corrupt data.
    Everything else means the stored envelope failed authentication. The two are kept
    apart so an operator sees a configuration error while a damaged/tampered row is not
    mistaken for a missing key.
    """
    if isinstance(
        exc,
        (
            core.waiver_crypto.MasterKeyUnavailable,
            core.waiver_crypto.InvalidMasterKey,
        ),
    ):
        raise WaiverEncryptionUnavailable() from exc
    raise WaiverSignatureUnreadable() from exc


def _signature_secrets(signature: WaiverSignature) -> core.waiver_crypto.WaiverSecrets:
    try:
        return core.waiver_crypto.decrypt(
            signature.wrapped_data_key,
            signature.encrypted_payload,
            form_id=signature.form_id,
            account_id=signature.account_id,
        )
    except core.waiver_crypto.WaiverCryptoError as exc:
        _crypto_error(exc)
        raise  # unreachable; keeps the type checker satisfied


def _new_signature_secrets(
    secrets_value: core.waiver_crypto.WaiverSecrets,
    *,
    form_id: int,
    account_id: int,
) -> tuple[bytes, bytes]:
    try:
        return core.waiver_crypto.encrypt_new(
            secrets_value, form_id=form_id, account_id=account_id
        )
    except core.waiver_crypto.WaiverCryptoError as exc:
        _crypto_error(exc)
        raise


def _reencrypt_signature_secrets(
    wrapped_key: bytes,
    secrets_value: core.waiver_crypto.WaiverSecrets,
    *,
    form_id: int,
    account_id: int,
) -> bytes:
    try:
        return core.waiver_crypto.reencrypt(
            wrapped_key,
            secrets_value,
            form_id=form_id,
            account_id=account_id,
        )
    except core.waiver_crypto.WaiverCryptoError as exc:
        _crypto_error(exc)
        raise


def _signature_view(signature: WaiverSignature, slots=None) -> WaiverSignatureView:
    secrets_value = _signature_secrets(signature)
    return WaiverSignatureView(
        id=signature.id,
        formId=signature.form_id,
        signatureName=secrets_value.signature_name,
        signatures=_signature_values(secrets_value, slots or []),
        signedAt=_iso(signature.signed_at),
        amendedAt=_iso(signature.amended_at) if signature.amended_at else None,
        formVersion=signature.form_version,
        answers=secrets_value.answers,
        amendments=secrets_value.amendments,
    )


def _summary(form: WaiverForm, signature_count: int) -> WaiverFormSummary:
    return WaiverFormSummary(
        id=form.id,
        title=form.title,
        audience=form.audience,
        dueAt=_date_text(form.due_at),
        active=form.active,
        version=form.version,
        questionCount=len(form.questions or []),
        signatureCount=signature_count,
        signatures=_slot_models(form.signature_slots),
        overdue=_is_overdue(form.due_at),
    )


# --- signer side -----------------------------------------------------------------------


def list_my_waivers(db: Session, account_id: int, role: str) -> list[WaiverListItem]:
    """Active forms assigned to this role, with status only - never answers."""
    forms = db.scalars(
        select(WaiverForm).where(WaiverForm.active.is_(True)).order_by(WaiverForm.id)
    ).all()
    signed = {
        row.form_id: row
        for row in db.scalars(
            select(WaiverSignature).where(WaiverSignature.account_id == account_id)
        ).all()
    }

    items: list[WaiverListItem] = []
    for form in forms:
        if not _matches_audience(form.audience, role):
            continue
        signature = signed.get(form.id)
        questions = form.questions or []
        items.append(
            WaiverListItem(
                id=form.id,
                title=form.title,
                description=form.description,
                status="signed" if signature else "pending",
                signedAt=_iso(signature.signed_at) if signature else None,
                amendedAt=_iso(signature.amended_at) if signature and signature.amended_at else None,
                dueAt=_date_text(form.due_at),
                overdue=_is_overdue(form.due_at),
                questionCount=len(questions),
                requiredCount=sum(1 for item in questions if item.get("required")),
            )
        )
    return items


def get_form_for_signing(db: Session, form_id: int, role: str) -> WaiverFormView:
    form = _form_or_404(db, form_id)
    if not form.active or not _matches_audience(form.audience, role):
        # Deliberately the same error: a delegate should not learn an advisor form exists.
        raise WaiverNotFound()
    return WaiverFormView(
        id=form.id,
        title=form.title,
        description=form.description,
        agreement=form.agreement or "",
        signatures=_slot_models(form.signature_slots),
        version=form.version,
        dueAt=_date_text(form.due_at),
        overdue=_is_overdue(form.due_at),
        questions=_questions_out(form.questions),
        versions=_versions_out(form),
    )


def get_my_signature(db: Session, form_id: int, account_id: int) -> WaiverSignatureView:
    signature = db.scalars(
        select(WaiverSignature).where(
            WaiverSignature.form_id == form_id,
            WaiverSignature.account_id == account_id,
        )
    ).first()
    if signature is None:
        raise WaiverSignatureNotFound()
    form = db.get(WaiverForm, form_id)
    return _signature_view(signature, form.signature_slots if form else None)


def sign_waiver(
    db: Session,
    form_id: int,
    account_id: int,
    role: str,
    *,
    signature_name: str = "",
    signatures: dict | None = None,
    answers: dict,
    actor: str,
) -> WaiverSignResponse:
    """Sign, or amend an existing signature. The row is upserted, not duplicated."""
    form = _form_or_404(db, form_id)
    if not form.active or not _matches_audience(form.audience, role):
        raise WaiverNotFound()

    slots = _signature_slots(form)
    supplied = {str(key): str(value) for key, value in (signatures or {}).items()}
    if supplied:
        unknown = sorted(set(supplied) - {row["id"] for row in slots})
        if unknown:
            raise WaiverAnswerInvalid(f"Unknown signature id: {', '.join(unknown)}.")
    else:
        # Legacy single-signature client: its name fills the only slot.
        supplied = {slots[0]["id"]: signature_name or ""}

    signatures_value: list[dict] = []
    missing_signatures: list[str] = []
    for slot in slots:
        name = (supplied.get(slot["id"]) or "").strip()
        if not name:
            missing_signatures.append(slot["label"])
            continue
        if len(name) > 120:
            raise WaiverAnswerInvalid(f"“{slot['label']}” is longer than 120 characters.")
        signatures_value.append({"id": slot["id"], "label": slot["label"], "name": name})
    if missing_signatures:
        raise WaiverAnswerInvalid(f"Signature required: {', '.join(missing_signatures)}.")
    name = signatures_value[0]["name"]

    cleaned = _clean_answers(form.questions, answers)

    existing = db.scalars(
        select(WaiverSignature).where(
            WaiverSignature.form_id == form_id,
            WaiverSignature.account_id == account_id,
        )
    ).first()

    now = utcnow()
    resubmitted = existing is not None
    if existing is None:
        secrets_value = core.waiver_crypto.make_secrets(
            answers=cleaned,
            signature_name=name,
            signatures=signatures_value,
            amendments=[],
        )
        wrapped_key, encrypted_payload = _new_signature_secrets(
            secrets_value, form_id=form_id, account_id=account_id
        )
        signature = WaiverSignature(
            form_id=form_id,
            account_id=account_id,
            # Read inside the transaction, so a concurrent edit cannot stamp a version the
            # signer never saw.
            form_version=form.version,
            signed_at=now,
            wrapped_data_key=wrapped_key,
            encrypted_payload=encrypted_payload,
        )
        db.add(signature)
    else:
        previous = _signature_secrets(existing)
        history = list(previous.amendments or [])
        history.append(
            {
                "answers": dict(previous.answers or {}),
                "formVersion": existing.form_version,
                "signatureName": previous.signature_name,
                "signatures": list(previous.signatures or []),
                "signedAt": _iso(existing.signed_at),
            }
        )
        # Keep the per-signature DEK: an amendment updates this signature, not a new one.
        secrets_value = core.waiver_crypto.make_secrets(
            answers=cleaned,
            signature_name=name,
            signatures=signatures_value,
            amendments=history[-MAX_AMENDMENTS:],
        )
        existing.encrypted_payload = _reencrypt_signature_secrets(
            existing.wrapped_data_key,
            secrets_value,
            form_id=form_id,
            account_id=account_id,
        )
        existing.form_version = form.version
        existing.amended_at = now

    db.commit()
    if existing is None:
        db.refresh(signature)
        result_at, amended_at = signature.signed_at, None
    else:
        result_at, amended_at = existing.signed_at, existing.amended_at

    core.audit.business(
        "waiver.amended" if resubmitted else "waiver.signed",
        actor=actor,
        form=form_id,
        account=account_id,
        version=form.version,
    )

    return WaiverSignResponse(
        resubmitted=resubmitted,
        signedAt=_iso(result_at),
        amendedAt=_iso(amended_at) if amended_at else None,
    )


# --- admin side ------------------------------------------------------------------------


def list_forms(db: Session) -> list[WaiverFormSummary]:
    counts = dict(
        db.execute(
            select(WaiverSignature.form_id, func.count()).group_by(WaiverSignature.form_id)
        ).all()
    )
    forms = db.scalars(select(WaiverForm).order_by(WaiverForm.id)).all()
    return [_summary(form, int(counts.get(form.id, 0))) for form in forms]


def get_form_detail(db: Session, form_id: int) -> WaiverFormDetail:
    form = _form_or_404(db, form_id)
    signed_versions = dict(
        db.execute(
            select(WaiverSignature.form_version, func.count())
            .where(WaiverSignature.form_id == form_id)
            .group_by(WaiverSignature.form_version)
        ).all()
    )
    summary = _summary(form, _signature_count(db, form_id))
    return WaiverFormDetail(
        **summary.model_dump(),
        description=form.description,
        agreement=form.agreement or "",
        questions=_questions_out(form.questions),
        versions=_versions_out(form),
        signedVersions={str(key): int(value) for key, value in signed_versions.items()},
    )


def create_form(db: Session, payload: WaiverFormInput, *, actor: str) -> WaiverFormDetail:
    questions = _clean_questions(payload.questions)
    signature_slots = _clean_signature_slots(payload.signatures)
    now = utcnow()
    form = WaiverForm(
        title=payload.title.strip(),
        description=payload.description or "",
        agreement=payload.agreement or "",
        audience=payload.audience,
        questions=questions,
        signature_slots=signature_slots,
        version=1,
        versions=[
            {
                "version": 1,
                "label": "v1",
                "savedAt": _iso(now),
                "title": payload.title.strip(),
                "description": payload.description or "",
                "agreement": payload.agreement or "",
                "audience": payload.audience,
                "signatures": signature_slots,
                "questions": questions,
            }
        ],
        due_at=payload.dueAt,
        active=True,
        updated_at=now,
        updated_by=actor,
    )
    db.add(form)
    db.commit()
    db.refresh(form)

    core.audit.business("waiver.form.created", actor=actor, form=form.id, title=form.title)
    return get_form_detail(db, form.id)


def update_form(
    db: Session, form_id: int, payload: WaiverFormUpdate, *, actor: str
) -> WaiverFormDetail:
    form = _form_or_404(db, form_id)
    questions = _clean_questions(payload.questions)
    # Omitted signatures on an update keep the form's existing lines.
    signature_slots = (
        _clean_signature_slots(payload.signatures)
        if payload.signatures
        else _signature_slots(form)
    )
    changed = _content(form) != _content(payload, signature_slots)

    if changed:
        count = _signature_count(db, form_id)
        if count and payload.confirmSigned != count:
            # The editor shows the count; a mismatch means the page was stale or a script
            # never saw the warning.
            raise WaiverConfirmationMismatch(count)

    now = utcnow()
    if changed:
        form.version += 1
        form.questions = questions
        form.signature_slots = signature_slots
        form.versions = [
            *(form.versions or []),
            {
                "version": form.version,
                "label": f"v{form.version}",
                "savedAt": _iso(now),
                "title": payload.title.strip(),
                "description": payload.description or "",
                "agreement": payload.agreement or "",
                "audience": payload.audience,
                "signatures": signature_slots,
                "questions": questions,
            },
        ]

    form.title = payload.title.strip()
    form.description = payload.description or ""
    form.agreement = payload.agreement or ""
    form.audience = payload.audience
    if payload.signatures:
        form.signature_slots = signature_slots
    form.due_at = payload.dueAt
    form.updated_at = now
    form.updated_by = actor
    db.commit()
    db.refresh(form)

    core.audit.business(
        "waiver.form.updated",
        actor=actor,
        form=form.id,
        version=form.version,
        changed=changed,
    )
    return get_form_detail(db, form_id)


def set_active(db: Session, form_id: int, active: bool, *, actor: str) -> WaiverFormDetail:
    form = _form_or_404(db, form_id)
    form.active = active
    form.updated_at = utcnow()
    form.updated_by = actor
    db.commit()
    db.refresh(form)

    core.audit.business(
        "waiver.form.published" if active else "waiver.form.archived",
        actor=actor,
        form=form.id,
    )
    return get_form_detail(db, form_id)


def delete_form(db: Session, form_id: int, *, actor: str) -> None:
    form = _form_or_404(db, form_id)
    count = _signature_count(db, form_id)
    if count:
        raise WaiverHasSignatures(count)

    title = form.title
    db.delete(form)
    db.commit()
    core.audit.business("waiver.form.deleted", actor=actor, form=form_id, title=title)


def list_signatures(
    db: Session, *, form_id: int | None = None, school: str | None = None
) -> list[WaiverSignatureRow]:
    """Every signature, sorted by school, then advisors before delegates, then person."""
    person = case(
        (
            Delegates.country.is_not(None),
            Delegates.country + " (" + Delegates.committee + ")",
        ),
        else_=Account.name,
    )

    statement = (
        select(
            WaiverSignature,
            WaiverForm.title,
            WaiverForm.due_at,
            WaiverForm.signature_slots,
            Account.role,
            Account.name,
            Delegates.country,
            Delegates.committee,
            School.school_name,
        )
        .join(WaiverForm, WaiverSignature.form_id == WaiverForm.id)
        .join(Account, WaiverSignature.account_id == Account.id)
        .outerjoin(Delegates, Delegates.account_id == Account.id)
        .outerjoin(
            School,
            or_(School.account_id == Delegates.school_id, School.account_id == Account.id),
        )
        .order_by(School.school_name, case((Account.role == "advisor", 0), else_=1), person)
    )
    if form_id is not None:
        statement = statement.where(WaiverSignature.form_id == form_id)
    if school:
        statement = statement.where(School.school_name == school)

    rows: list[WaiverSignatureRow] = []
    for signature, title, due_at, slots, role, name, country, committee, school_name in db.execute(
        statement
    ).all():
        secrets_value = _signature_secrets(signature)
        label = f"{country} ({committee})" if country and committee else (name or "Unknown")
        rows.append(
            WaiverSignatureRow(
                id=signature.id,
                formId=signature.form_id,
                formTitle=title,
                school=school_name or "No school",
                role=role,
                person=label,
                signatureName=secrets_value.signature_name,
                signatures=[
                    WaiverSignatureValue(
                        id=str(row.get("id")),
                        label=str(row.get("label", "Signature")),
                        name=str(row.get("name", "")),
                    )
                    for row in (
                        secrets_value.signatures
                        or [
                            {
                                "id": _signature_slots({"signatures": slots})[0]["id"],
                                "label": _signature_slots({"signatures": slots})[0]["label"],
                                "name": secrets_value.signature_name,
                            }
                        ]
                    )
                ],
                signedAt=_iso(signature.signed_at),
                amendedAt=_iso(signature.amended_at) if signature.amended_at else None,
                formVersion=signature.form_version,
                dueAt=_date_text(due_at),
                overdue=_is_overdue(due_at),
            )
        )
    return rows


def get_signature_detail(db: Session, signature_id: int) -> WaiverSignatureDetail:
    signature = db.get(WaiverSignature, signature_id)
    if signature is None:
        raise WaiverSignatureNotFound()
    form = _form_or_404(db, signature.form_id)
    return WaiverSignatureDetail(
        signature=_signature_view(signature, form.signature_slots),
        form=_summary(form, _signature_count(db, form.id)),
        versions=_versions_out(form),
    )


def delete_signature(db: Session, signature_id: int, *, actor: str) -> None:
    """Remove one signature so the person can sign again. The form is untouched."""
    signature = db.get(WaiverSignature, signature_id)
    if signature is None:
        raise WaiverSignatureNotFound()

    form_id = signature.form_id
    account_id = signature.account_id
    db.delete(signature)
    db.commit()
    core.audit.business(
        "waiver.signature.deleted", actor=actor, form=form_id, account=account_id
    )
