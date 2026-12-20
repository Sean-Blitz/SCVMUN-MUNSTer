"""Event Program endpoints: the public page and the Admin -> Event Program editor.

The public routes are intentionally unauthenticated, like the page they serve. The admin
routes carry the same content shape, add image upload/delete, and are gated by the admin
role.
"""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

import core.audit
import core.program_images
from API.dependencies import CurrentUser, get_current_user, require_roles
from core.domain import errors as domain_errors
from core.domain import program as program_domain
from crud.db import get_db
from schemas.request_models import ProgramContentRequest, ProgramReleaseRequest
from schemas.response_models import (
    ProgramImage,
    ProgramImageDeleteResponse,
    ProgramNotReleasedResponse,
    ProgramReleaseResponse,
    ProgramResponse,
)

router = APIRouter(prefix="/program", tags=["program"])
admin_router = APIRouter(
    prefix="/admin/program",
    tags=["admin"],
    dependencies=[Depends(require_roles("admin"))],
)


def _program_error(exc: domain_errors.DomainError) -> HTTPException:
    """Translate an Event Program domain failure into the HTTP response the UI expects."""
    if isinstance(exc, domain_errors.ProgramImageNotFound):
        return HTTPException(status.HTTP_404_NOT_FOUND, "That program image is not available.")
    if isinstance(exc, domain_errors.ProgramImageTypeNotAllowed):
        return HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Upload a JPG, PNG, WebP or GIF image.",
        )
    if isinstance(exc, domain_errors.ProgramImageTooLarge):
        return HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"The image is larger than {exc.limit_mb} MB.",
        )
    if isinstance(exc, domain_errors.ProgramImageStorageFailed):
        return HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "The image could not be stored. Try again.",
        )
    if isinstance(exc, domain_errors.ProgramImageInUse):
        return HTTPException(
            status.HTTP_409_CONFLICT,
            "That image is still used by the saved program. Remove it from the section "
            "and save the program first.",
        )
    if isinstance(exc, domain_errors.ProgramImageReferenceMissing):
        ids = ", ".join(str(image_id) for image_id in exc.image_ids)
        return HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Image(s) {ids} no longer exist. Reload the program and try again.",
        )
    if isinstance(exc, domain_errors.InvalidUrl):
        return HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "A restaurant ping URL must be a full http(s) address.",
        )
    return HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Internal server error.")


# --- public page -----------------------------------------------------------------------


@router.get("", response_model=ProgramResponse | ProgramNotReleasedResponse)
def get_program(
    db: Annotated[Session, Depends(get_db)],
) -> ProgramResponse | ProgramNotReleasedResponse:
    """The whole Event Program for the public page, or its not-released notice."""
    return program_domain.get_public_program(db)


@router.get("/images/{image_id}")
def get_program_image(
    image_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> FileResponse:
    """Serve an uploaded program image from the filesystem (the bytes are not in Postgres)."""
    try:
        stored = program_domain.get_program_image_file(db, image_id)
    except domain_errors.DomainError as exc:
        raise _program_error(exc) from exc
    return FileResponse(stored.path, media_type=stored.content_type)


# --- admin editor ----------------------------------------------------------------------


@admin_router.get("", response_model=ProgramResponse)
def get_admin_program(
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ProgramResponse:
    """Everything the Event Program editor reads, including image URLs and ids."""
    return program_domain.get_program(db)


@admin_router.put("", response_model=ProgramResponse)
def save_program(
    payload: ProgramContentRequest,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ProgramResponse:
    """Save the whole document. Removed images are deleted after the new document lands."""
    try:
        return program_domain.save_program(
            db, payload, actor=core.audit.actor(user)
        )
    except domain_errors.DomainError as exc:
        raise _program_error(exc) from exc


@admin_router.patch("/release", response_model=ProgramReleaseResponse)
def set_program_release(
    payload: ProgramReleaseRequest,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ProgramReleaseResponse:
    """Flip the "Display program" switch without touching the content document."""
    released = program_domain.set_program_released(
        db, payload.released, actor=core.audit.actor(user)
    )
    return ProgramReleaseResponse(released=released)


@admin_router.post("/images", response_model=ProgramImage, status_code=status.HTTP_201_CREATED)
async def upload_program_image(
    user: Annotated[CurrentUser, Depends(get_current_user)],
    image: Annotated[UploadFile, File(description="Event Program image")],
    db: Annotated[Session, Depends(get_db)],
) -> ProgramImage:
    """Upload one image; the editor stores its returned id in the document and saves."""
    limit_mb = core.program_images.MAX_PROGRAM_IMAGE_BYTES // (1024 * 1024)
    if image.size is not None and image.size > core.program_images.MAX_PROGRAM_IMAGE_BYTES:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"The image is larger than {limit_mb} MB.",
        )

    data = await image.read()
    filename = Path((image.filename or "").strip()).name
    try:
        return await run_in_threadpool(
            program_domain.upload_program_image,
            db,
            data=data,
            original_name=filename,
            actor=core.audit.actor(user),
        )
    except domain_errors.DomainError as exc:
        raise _program_error(exc) from exc


@admin_router.delete("/images/{image_id}", response_model=ProgramImageDeleteResponse)
def delete_program_image(
    image_id: int,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ProgramImageDeleteResponse:
    """Delete an image that the saved document no longer references."""
    try:
        program_domain.delete_program_image(
            db, image_id, actor=core.audit.actor(user)
        )
    except domain_errors.DomainError as exc:
        raise _program_error(exc) from exc
    return ProgramImageDeleteResponse(deleted=True)
