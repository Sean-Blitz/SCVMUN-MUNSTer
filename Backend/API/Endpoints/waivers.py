"""Waiver endpoints (§9 in the contract).

Two namespaces in one module because they are one feature and share the error mapping:

    /waivers/*        a delegate or advisor reads what is assigned and signs it
    /admin/waivers/*  an admin writes forms and reads every signature

The signer routes never return answers in a list; the answers live behind
`GET /waivers/{id}/signature`, so a page load cannot leak personal information.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from API.dependencies import CurrentUser, get_current_user, require_roles

import core.audit
from core.domain import errors as domain_errors
from core.domain import waivers as waivers_domain
from crud.db import get_db
from schemas.request_models import (
    WaiverActiveRequest,
    WaiverFormInput,
    WaiverFormUpdate,
    WaiverSignRequest,
)
from schemas.response_models import (
    WaiverFormDetail,
    WaiverFormSummary,
    WaiverFormView,
    WaiverListItem,
    WaiverSignatureDetail,
    WaiverSignatureRow,
    WaiverSignatureView,
    WaiverSignResponse,
)

router = APIRouter(
    prefix="/waivers",
    tags=["waivers"],
    dependencies=[Depends(require_roles("delegate", "advisor"))],
)
admin_router = APIRouter(
    prefix="/admin/waivers",
    tags=["admin"],
    dependencies=[Depends(require_roles("admin"))],
)


def _waiver_error(exc: domain_errors.DomainError) -> HTTPException:
    """Translate a waiver domain failure into the status the contract documents."""
    if isinstance(exc, domain_errors.WaiverNotFound):
        return HTTPException(status.HTTP_404_NOT_FOUND, "That waiver is not available.")
    if isinstance(exc, domain_errors.WaiverSignatureNotFound):
        return HTTPException(status.HTTP_404_NOT_FOUND, "You have not signed that form.")
    if isinstance(exc, domain_errors.WaiverEncryptionUnavailable):
        return HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Waiver encryption is not configured.",
        )
    if isinstance(exc, domain_errors.WaiverSignatureUnreadable):
        return HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "That waiver signature could not be read.",
        )
    if isinstance(exc, domain_errors.WaiverQuestionInvalid):
        return HTTPException(status.HTTP_400_BAD_REQUEST, exc.message)
    if isinstance(exc, domain_errors.WaiverAnswerInvalid):
        return HTTPException(status.HTTP_400_BAD_REQUEST, exc.message)
    if isinstance(exc, domain_errors.WaiverConfirmationMismatch):
        return HTTPException(
            status.HTTP_409_CONFLICT,
            f"{exc.signer_count} people have already signed this form. "
            "Send confirmSigned with that count to publish a new version.",
        )
    if isinstance(exc, domain_errors.WaiverHasSignatures):
        return HTTPException(
            status.HTTP_409_CONFLICT,
            f"This form has {exc.signer_count} signature(s). Archive it instead of deleting it.",
        )
    return HTTPException(status.HTTP_400_BAD_REQUEST, "That waiver request could not be completed.")


# --- signer routes ---------------------------------------------------------------------


@router.get("", response_model=list[WaiverListItem])
def list_my_waivers(
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> list[WaiverListItem]:
    """
        Return the active forms assigned to the caller's role.

        Status only: `pending`/`signed` plus the dates. Answers are never included here; they
        are fetched from `/waivers/{id}/signature` when the signer asks to see them, so an
        ordinary page load transmits no personal information."""
    return waivers_domain.list_my_waivers(db, user.id, user.role)


@router.get("/{form_id}", response_model=WaiverFormView)
def get_waiver(
    form_id: int,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> WaiverFormView:
    """
        Return one form to fill, with its questions and version history.

        An inactive form, or one outside the caller's audience, is a `404` rather than a
        `403`: a delegate should not learn that an advisor form exists."""
    try:
        return waivers_domain.get_form_for_signing(db, form_id, user.role)
    except domain_errors.DomainError as exc:
        raise _waiver_error(exc) from exc


@router.get("/{form_id}/signature", response_model=WaiverSignatureView)
def get_my_signature(
    form_id: int,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> WaiverSignatureView:
    """
        Return the caller's own stored answers, for the "View what I signed" state.

        A separate request on purpose: this is the only signer route that carries answers.
        `amendments` holds earlier submissions, newest last."""
    try:
        return waivers_domain.get_my_signature(db, form_id, user.id)
    except domain_errors.DomainError as exc:
        raise _waiver_error(exc) from exc


@router.post("/{form_id}/sign", response_model=WaiverSignResponse)
def sign_waiver(
    form_id: int,
    payload: WaiverSignRequest,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> WaiverSignResponse:
    """
        Sign a form, or amend an existing signature.

        The row is upserted rather than duplicated: `signedAt` stays the first signature and
        `amendedAt` records the resubmission. The previous answers are appended to the
        signature's amendment list, so a waiver cannot be silently rewritten.

        Required answers, unknown question ids, blank names and over-long answers are `400`.
        The stored `formVersion` is the version read inside this transaction."""
    try:
        return waivers_domain.sign_waiver(
            db,
            form_id,
            user.id,
            user.role,
            signature_name=payload.signatureName,
            signatures=payload.signatures,
            answers=payload.answers,
            actor=core.audit.actor(user),
        )
    except domain_errors.DomainError as exc:
        raise _waiver_error(exc) from exc


# --- admin routes ----------------------------------------------------------------------
# Declared before `/{form_id}` so "signatures" is not parsed as a form id.


@admin_router.get("/signatures", response_model=list[WaiverSignatureRow])
def list_signatures(
    db: Session = Depends(get_db),
    formId: int | None = Query(default=None, description="Only this form"),
    school: str | None = Query(default=None, description="Only this school's name"),
) -> list[WaiverSignatureRow]:
    """
        Every signature, sorted by school, then advisors before delegates, then person.

        `signatureName` is the typed name - this list exists so an admin can check it against
        the person. It carries no answers; those come from the per-signature detail."""
    return waivers_domain.list_signatures(db, form_id=formId, school=school)


@admin_router.get("/signatures/{signature_id}", response_model=WaiverSignatureDetail)
def get_signature_detail(
    signature_id: int,
    db: Session = Depends(get_db),
) -> WaiverSignatureDetail:
    """
        One signature with the form it was given under.

        This is the only endpoint that returns somebody's answers to an admin, and it is one
        row at a time. `versions` carries every form version, current one flagged, so the
        view can switch between them without another request."""
    try:
        return waivers_domain.get_signature_detail(db, signature_id)
    except domain_errors.DomainError as exc:
        raise _waiver_error(exc) from exc


@admin_router.delete("/signatures/{signature_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_signature(
    signature_id: int,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> None:
    """Remove one signature so the person can sign again. The form and its other signatures
    are untouched."""
    try:
        waivers_domain.delete_signature(db, signature_id, actor=core.audit.actor(user))
    except domain_errors.DomainError as exc:
        raise _waiver_error(exc) from exc


@admin_router.get("", response_model=list[WaiverFormSummary])
def list_forms(db: Session = Depends(get_db)) -> list[WaiverFormSummary]:
    """Every form with its signature count, purpose aside from editing."""
    return waivers_domain.list_forms(db)


@admin_router.post("", response_model=WaiverFormDetail, status_code=status.HTTP_201_CREATED)
def create_form(
    payload: WaiverFormInput,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> WaiverFormDetail:
    """Create a form. Questions without an `id` get one; ids must be unique."""
    try:
        return waivers_domain.create_form(db, payload, actor=core.audit.actor(user))
    except domain_errors.DomainError as exc:
        raise _waiver_error(exc) from exc


@admin_router.get("/{form_id}", response_model=WaiverFormDetail)
def get_form_detail(form_id: int, db: Session = Depends(get_db)) -> WaiverFormDetail:
    """One form with everything the editor and the warning banner need."""
    try:
        return waivers_domain.get_form_detail(db, form_id)
    except domain_errors.DomainError as exc:
        raise _waiver_error(exc) from exc


@admin_router.put("/{form_id}", response_model=WaiverFormDetail)
def update_form(
    form_id: int,
    payload: WaiverFormUpdate,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> WaiverFormDetail:
    """
        Update a form.

        A structural change to `questions` bumps the version and requires `confirmSigned` to
        equal the current signer count (`409` otherwise). Editing the title, description,
        audience or due date never does, and existing signatures are never rewritten."""
    try:
        return waivers_domain.update_form(db, form_id, payload, actor=core.audit.actor(user))
    except domain_errors.DomainError as exc:
        raise _waiver_error(exc) from exc


@admin_router.patch("/{form_id}", response_model=WaiverFormDetail)
def set_form_active(
    form_id: int,
    payload: WaiverActiveRequest,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> WaiverFormDetail:
    """Archive (`active: false`) or republish a form. Archiving keeps every signature."""
    try:
        return waivers_domain.set_active(
            db, form_id, payload.active, actor=core.audit.actor(user)
        )
    except domain_errors.DomainError as exc:
        raise _waiver_error(exc) from exc


@admin_router.delete("/{form_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_form(
    form_id: int,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> None:
    """Delete an unsigned form. A form with signatures is `409`; archive it instead."""
    try:
        waivers_domain.delete_form(db, form_id, actor=core.audit.actor(user))
    except domain_errors.DomainError as exc:
        raise _waiver_error(exc) from exc
