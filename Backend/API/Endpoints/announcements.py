"""Full-screen announcements: recipient reads, acknowledgements, and admin editing."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

import core.announcement_images as image_storage
import core.audit
from API.dependencies import CurrentUser, get_current_user, require_roles
from core.domain import announcements as domain
from core.domain import errors as domain_errors
from crud.db import get_db
from schemas.request_models import (
    AnnouncementAcknowledgeRequest,
    AnnouncementCreateRequest,
    AnnouncementUpdateRequest,
)
from schemas.response_models import (
    AdminAnnouncementCurrentResponse,
    AnnouncementCurrentResponse,
    AnnouncementImageUploadResponse,
    AnnouncementAdminMessage,
)

router = APIRouter(prefix="/announcements", tags=["announcements"])
admin_router = APIRouter(
    prefix="/admin/announcements",
    tags=["admin"],
    dependencies=[Depends(require_roles("admin"))],
)


def _error(exc: domain_errors.DomainError) -> HTTPException:
    if isinstance(exc, domain_errors.AnnouncementNotFound):
        return HTTPException(status.HTTP_404_NOT_FOUND, "That announcement is not available.")
    if isinstance(exc, domain_errors.AnnouncementRoleConflict):
        return HTTPException(
            status.HTTP_409_CONFLICT,
            f"The {exc.role} role already has an announcement. Edit or withdraw it first.",
        )
    if isinstance(exc, domain_errors.AnnouncementInvalid):
        return HTTPException(status.HTTP_400_BAD_REQUEST, exc.message)
    if isinstance(exc, domain_errors.AnnouncementRevisionConflict):
        return HTTPException(
            status.HTTP_409_CONFLICT,
            "This announcement changed. Reload the latest version and try again.",
        )
    if isinstance(exc, domain_errors.AnnouncementImageTooLarge):
        return HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"The image is larger than {exc.limit_mb} MB.",
        )
    if isinstance(exc, domain_errors.AnnouncementImageStorageFailed):
        return HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "The image could not be stored. Try again.",
        )
    return HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Internal server error.")


@router.get(
    "/current",
    response_model=AnnouncementCurrentResponse | AdminAnnouncementCurrentResponse,
)
def get_current_announcement(
    response: Response,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AnnouncementCurrentResponse | AdminAnnouncementCurrentResponse:
    """The caller's role's current announcement, or all roles and records for an admin."""
    if user.role not in (*domain.ROLES, "admin"):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "You do not have permission to access this resource.",
        )
    result = domain.current_for_user(db, account_id=user.id, role=user.role)
    response.headers["Cache-Control"] = "private, no-store"
    return result


@router.post(
    "/{announcement_id}/acknowledge",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles("delegate", "advisor", "chair"))],
)
def acknowledge_announcement(
    announcement_id: int,
    payload: AnnouncementAcknowledgeRequest,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Record that this account accepted this revision."""
    try:
        domain.acknowledge(
            db,
            announcement_id,
            account_id=user.id,
            role=user.role,
            revision=payload.revision,
        )
    except domain_errors.DomainError as exc:
        raise _error(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{announcement_id}/image")
def get_announcement_image(
    announcement_id: int,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> FileResponse:
    """Serve an image only to an admin or a role that can see the announcement."""
    try:
        path, content_type = domain.get_image_file(
            db, announcement_id, viewer_role=user.role
        )
    except domain_errors.DomainError as exc:
        raise _error(exc) from exc
    return FileResponse(
        path,
        media_type=content_type,
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@admin_router.post(
    "", response_model=AnnouncementAdminMessage, status_code=status.HTTP_201_CREATED
)
def create_announcement(
    payload: AnnouncementCreateRequest,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AnnouncementAdminMessage:
    try:
        return domain.create_announcement(
            db,
            roles=payload.roles,
            body_markdown=payload.bodyMarkdown,
            image_id=payload.imageId,
            image_alt=payload.imageAlt,
            actor=core.audit.actor(user),
        )
    except domain_errors.DomainError as exc:
        raise _error(exc) from exc


@admin_router.patch("/{announcement_id}", response_model=AnnouncementAdminMessage)
def update_announcement(
    announcement_id: int,
    payload: AnnouncementUpdateRequest,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AnnouncementAdminMessage:
    changes = {
        key: getattr(payload, key)
        for key in payload.model_fields_set
        if key != "expectedRevision"
    }
    try:
        return domain.update_announcement(
            db,
            announcement_id,
            expected_revision=payload.expectedRevision,
            changes=changes,
            actor=core.audit.actor(user),
        )
    except domain_errors.DomainError as exc:
        raise _error(exc) from exc


@admin_router.delete("/{announcement_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_announcement(
    announcement_id: int,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    try:
        domain.delete_announcement(
            db, announcement_id, actor=core.audit.actor(user)
        )
    except domain_errors.DomainError as exc:
        raise _error(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@admin_router.post(
    "/images",
    response_model=AnnouncementImageUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_announcement_image(
    user: Annotated[CurrentUser, Depends(get_current_user)],
    image: Annotated[UploadFile, File(description="Announcement image")],
    db: Annotated[Session, Depends(get_db)],
) -> AnnouncementImageUploadResponse:
    limit_mb = image_storage.MAX_ANNOUNCEMENT_IMAGE_BYTES // (1024 * 1024)
    if image.size is not None and image.size > image_storage.MAX_ANNOUNCEMENT_IMAGE_BYTES:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"The image is larger than {limit_mb} MB.",
        )
    data = await image.read()
    try:
        return await run_in_threadpool(
            domain.upload_image,
            db,
            data=data,
            actor=core.audit.actor(user),
        )
    except domain_errors.DomainError as exc:
        raise _error(exc) from exc
