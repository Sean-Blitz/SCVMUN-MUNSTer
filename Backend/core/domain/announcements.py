"""Full-screen announcements: role visibility, admin editing, images and acknowledgements."""

from pathlib import Path
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import core.audit
import core.announcement_images as image_storage
from core.domain.errors import (
    AnnouncementImageStorageFailed,
    AnnouncementImageTooLarge,
    AnnouncementInvalid,
    AnnouncementNotFound,
    AnnouncementRevisionConflict,
    AnnouncementRoleConflict,
)
from crud.database_schema import (
    Announcement,
    AnnouncementAck,
    AnnouncementImage,
    AnnouncementRole,
)
from crud.db import utcnow
from schemas.response_models import (
    AdminAnnouncementCurrentResponse,
    AnnouncementAdminMessage,
    AnnouncementCurrentResponse,
    AnnouncementImageUploadResponse,
    AnnouncementImageView,
    AnnouncementMessage,
)

ROLES = ("delegate", "advisor", "chair")
BODY_LIMIT = 4000
ALT_LIMIT = 200


def _body(value: str | None) -> str:
    body = (value or "").strip()
    if not body:
        raise AnnouncementInvalid("Write a message for the announcement.")
    if len(body) > BODY_LIMIT:
        raise AnnouncementInvalid(f"The message must be at most {BODY_LIMIT} characters.")
    return body


def _alt(value: str | None, *, required: bool) -> str:
    alt = (value or "").strip()
    if required and not alt:
        raise AnnouncementInvalid("Add alt text for the image.")
    if len(alt) > ALT_LIMIT:
        raise AnnouncementInvalid(f"Alt text must be at most {ALT_LIMIT} characters.")
    return alt


def _roles(value: list[str]) -> list[str]:
    if not value:
        raise AnnouncementInvalid("Choose at least one role for the announcement.")
    if any(role not in ROLES for role in value):
        raise AnnouncementInvalid("Choose only delegate, advisor, and chair as announcement roles.")
    if len(set(value)) != len(value):
        raise AnnouncementInvalid("Choose each role once.")
    return [role for role in ROLES if role in value]


def _assert_roles_free(db: Session, roles: list[str], *, exclude_id: int | None = None) -> None:
    stmt = select(AnnouncementRole.role).where(AnnouncementRole.role.in_(roles))
    if exclude_id is not None:
        stmt = stmt.where(AnnouncementRole.announcement_id != exclude_id)
    taken = db.scalars(stmt).first()
    if taken is not None:
        raise AnnouncementRoleConflict(taken)


def _image_view(image: AnnouncementImage | None) -> AnnouncementImageView | None:
    if image is None:
        return None
    return AnnouncementImageView(id=image.id, alt=image.alt)


def _admin_message(db: Session, announcement: Announcement) -> AnnouncementAdminMessage:
    roles = list(
        db.scalars(
            select(AnnouncementRole.role).where(
                AnnouncementRole.announcement_id == announcement.id
            )
        ).all()
    )
    image = (
        db.get(AnnouncementImage, announcement.image_id)
        if announcement.image_id is not None
        else None
    )
    return AnnouncementAdminMessage(
        id=announcement.id,
        revision=announcement.revision,
        bodyMarkdown=announcement.body_markdown,
        image=_image_view(image),
        roles=[role for role in ROLES if role in roles],
        updatedAt=announcement.updated_at or announcement.created_at,
    )


def _current_for_role(db: Session, role: str) -> Announcement | None:
    return db.scalars(
        select(Announcement)
        .join(AnnouncementRole, AnnouncementRole.announcement_id == Announcement.id)
        .where(AnnouncementRole.role == role)
    ).first()


def current_for_user(
    db: Session, *, account_id: int, role: str
) -> AnnouncementCurrentResponse | AdminAnnouncementCurrentResponse:
    if role == "admin":
        return admin_current(db)

    announcement = _current_for_role(db, role)
    message = None
    if announcement is not None:
        image = (
            db.get(AnnouncementImage, announcement.image_id)
            if announcement.image_id is not None
            else None
        )
        ack = db.get(AnnouncementAck, (announcement.id, account_id, role))
        message = AnnouncementMessage(
            id=announcement.id,
            revision=announcement.revision,
            bodyMarkdown=announcement.body_markdown,
            image=_image_view(image),
            acknowledged=bool(ack and ack.revision == announcement.revision),
        )
    return AnnouncementCurrentResponse(messages={role: message})


def admin_current(db: Session) -> AdminAnnouncementCurrentResponse:
    announcements = list(
        db.scalars(select(Announcement).order_by(Announcement.id)).all()
    )
    views = [_admin_message(db, announcement) for announcement in announcements]
    by_role = {role: None for role in ROLES}
    for view in views:
        for role in view.roles:
            by_role[role] = view
    return AdminAnnouncementCurrentResponse(messages=by_role, announcements=views)


def _linked_image_elsewhere(db: Session, image_id: int, *, announcement_id: int | None = None) -> bool:
    stmt = select(Announcement.id).where(Announcement.image_id == image_id)
    if announcement_id is not None:
        stmt = stmt.where(Announcement.id != announcement_id)
    return db.scalar(stmt) is not None


def create_announcement(
    db: Session,
    *,
    roles: list[str],
    body_markdown: str,
    image_id: int | None,
    image_alt: str | None,
    actor: str,
) -> AnnouncementAdminMessage:
    target_roles = _roles(roles)
    body = _body(body_markdown)
    _assert_roles_free(db, target_roles)

    image = None
    if image_id is not None:
        image = db.get(AnnouncementImage, image_id)
        if image is None:
            raise AnnouncementInvalid("That image no longer exists. Upload it again.")
        if _linked_image_elsewhere(db, image_id):
            raise AnnouncementInvalid("That image is already attached to another announcement.")
        image.alt = _alt(image_alt, required=True)
    elif (image_alt or "").strip():
        raise AnnouncementInvalid("Add an image before adding alt text.")

    announcement = Announcement(
        body_markdown=body,
        image_id=image.id if image else None,
        revision=1,
    )
    db.add(announcement)
    db.flush()
    for role in target_roles:
        db.add(AnnouncementRole(announcement_id=announcement.id, role=role))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AnnouncementRoleConflict(
            "one of the selected roles already has an announcement"
        ) from None
    db.refresh(announcement)

    core.audit.business(
        "announcement.published",
        actor=actor,
        id=announcement.id,
        roles=",".join(target_roles),
        revision=announcement.revision,
    )
    return _admin_message(db, announcement)


def update_announcement(
    db: Session,
    announcement_id: int,
    *,
    expected_revision: int,
    changes: dict,
    actor: str,
) -> AnnouncementAdminMessage:
    announcement = db.get(Announcement, announcement_id)
    if announcement is None:
        raise AnnouncementNotFound(announcement_id)
    if expected_revision != announcement.revision:
        raise AnnouncementRevisionConflict(announcement.revision)

    changed = False
    content_changed = False

    body = announcement.body_markdown
    if "bodyMarkdown" in changes:
        body = _body(changes["bodyMarkdown"])
        if body != announcement.body_markdown:
            content_changed = True

    current_roles = set(
        db.scalars(
            select(AnnouncementRole.role).where(
                AnnouncementRole.announcement_id == announcement.id
            )
        ).all()
    )
    target_roles = current_roles
    if "roles" in changes:
        target_roles = set(_roles(changes["roles"]))
        _assert_roles_free(db, list(target_roles), exclude_id=announcement.id)
        if target_roles != current_roles:
            changed = True
            for role in current_roles - target_roles:
                db.execute(
                    delete(AnnouncementRole).where(
                        AnnouncementRole.announcement_id == announcement.id,
                        AnnouncementRole.role == role,
                    )
                )
                db.execute(
                    delete(AnnouncementAck).where(
                        AnnouncementAck.announcement_id == announcement.id,
                        AnnouncementAck.role == role,
                    )
                )
            for role in target_roles - current_roles:
                db.add(AnnouncementRole(announcement_id=announcement.id, role=role))

    current_image = (
        db.get(AnnouncementImage, announcement.image_id)
        if announcement.image_id is not None
        else None
    )
    target_image = current_image
    target_alt = current_image.alt if current_image else None
    remove_image = False
    old_file_name = None

    if "imageId" in changes:
        requested = changes["imageId"]
        if requested is None:
            target_image = None
            target_alt = None
            remove_image = current_image is not None
        elif current_image is not None and requested == current_image.id:
            target_image = current_image
        else:
            candidate = db.get(AnnouncementImage, requested)
            if candidate is None:
                raise AnnouncementInvalid("That image no longer exists. Upload it again.")
            if _linked_image_elsewhere(db, requested, announcement_id=announcement.id):
                raise AnnouncementInvalid("That image is already attached to another announcement.")
            target_image = candidate
            target_alt = None
    if current_image is not None and target_image is not current_image:
        old_file_name = current_image.file_name

    if "imageAlt" in changes:
        if changes["imageAlt"] is None:
            if target_image is not None:
                raise AnnouncementInvalid("Add alt text for the image.")
        else:
            alt_text = _alt(changes["imageAlt"], required=False)
            if target_image is None:
                if alt_text:
                    raise AnnouncementInvalid("Add an image before adding alt text.")
            else:
                target_alt = alt_text

    if target_image is None:
        if current_image is not None:
            content_changed = True
    else:
        if not target_alt:
            raise AnnouncementInvalid("Add alt text for the image.")
        if target_image is not current_image or target_alt != (current_image.alt if current_image else None):
            content_changed = True
            target_image.alt = target_alt

    if body != announcement.body_markdown:
        content_changed = True
    if content_changed or target_roles != current_roles or remove_image:
        changed = True
        announcement.body_markdown = body
        announcement.image_id = target_image.id if target_image else None
        if current_image is not None and target_image is not current_image:
            db.delete(current_image)
        if content_changed:
            announcement.revision += 1
        announcement.updated_at = utcnow()
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise AnnouncementRoleConflict(
                "one of the selected roles already has an announcement"
            ) from None
        if old_file_name:
            image_storage.delete_image(old_file_name)

    if not changed:
        return _admin_message(db, announcement)

    core.audit.business(
        "announcement.edited",
        actor=actor,
        id=announcement.id,
        roles=",".join(sorted(target_roles)),
        revision=announcement.revision,
    )
    return _admin_message(db, announcement)


def delete_announcement(db: Session, announcement_id: int, *, actor: str) -> None:
    announcement = db.get(Announcement, announcement_id)
    if announcement is None:
        raise AnnouncementNotFound(announcement_id)
    image = (
        db.get(AnnouncementImage, announcement.image_id)
        if announcement.image_id is not None
        else None
    )
    file_name = image.file_name if image else None

    db.delete(announcement)
    if image is not None:
        db.delete(image)
    db.commit()

    if file_name:
        image_storage.delete_image(file_name)
    core.audit.business(
        "announcement.withdrawn", actor=actor, id=announcement_id
    )


def acknowledge(
    db: Session,
    announcement_id: int,
    *,
    account_id: int,
    role: str,
    revision: int,
) -> None:
    announcement = db.get(Announcement, announcement_id)
    if announcement is None or db.get(
        AnnouncementRole, (announcement_id, role)
    ) is None:
        raise AnnouncementNotFound(announcement_id)
    if revision != announcement.revision:
        raise AnnouncementRevisionConflict(announcement.revision)

    ack = db.get(AnnouncementAck, (announcement_id, account_id, role))
    if ack is None:
        db.add(
            AnnouncementAck(
                announcement_id=announcement_id,
                account_id=account_id,
                role=role,
                revision=announcement.revision,
            )
        )
    else:
        ack.revision = announcement.revision
        ack.acknowledged_at = utcnow()
    db.commit()


def get_image_file(
    db: Session, announcement_id: int, *, viewer_role: str
) -> tuple[Path, str]:
    announcement = db.get(Announcement, announcement_id)
    if announcement is None:
        raise AnnouncementNotFound(announcement_id)
    if viewer_role != "admin" and db.get(
        AnnouncementRole, (announcement_id, viewer_role)
    ) is None:
        raise AnnouncementNotFound(announcement_id)
    if announcement.image_id is None:
        raise AnnouncementNotFound(announcement_id)
    image = db.get(AnnouncementImage, announcement.image_id)
    if image is None:
        raise AnnouncementNotFound(announcement_id)
    try:
        path = image_storage.image_path(image.file_name)
    except ValueError:
        raise AnnouncementNotFound(announcement_id) from None
    if not path.is_file():
        raise AnnouncementNotFound(announcement_id)
    return path, image.content_type


def _purge_stale_images(db: Session) -> None:
    linked = select(Announcement.image_id).where(Announcement.image_id.is_not(None))
    cutoff = utcnow() - timedelta(hours=24)
    stale = list(
        db.scalars(
            select(AnnouncementImage).where(
                AnnouncementImage.id.not_in(linked),
                AnnouncementImage.created_at < cutoff,
            )
        ).all()
    )
    if not stale:
        return
    names = [image.file_name for image in stale]
    for image in stale:
        db.delete(image)
    db.commit()
    for name in names:
        image_storage.delete_image(name)


def upload_image(
    db: Session, *, data: bytes, actor: str
) -> AnnouncementImageUploadResponse:
    _purge_stale_images(db)
    limit = core_announcement_limit()
    if len(data) > image_storage.MAX_ANNOUNCEMENT_IMAGE_BYTES:
        raise AnnouncementImageTooLarge(limit)
    content_type = image_storage.sniff_image_type(data)
    if content_type is None:
        raise AnnouncementInvalid("Upload a JPEG, PNG, or WebP image.")

    file_name = image_storage.new_image_name(content_type)
    try:
        image_storage.save_image(file_name, data)
    except OSError:
        raise AnnouncementImageStorageFailed() from None

    row = AnnouncementImage(
        file_name=file_name, content_type=content_type, size_bytes=len(data)
    )
    db.add(row)
    try:
        db.commit()
    except Exception:
        db.rollback()
        image_storage.delete_image(file_name)
        raise
    db.refresh(row)
    core.audit.business(
        "announcement.image_uploaded",
        actor=actor,
        id=row.id,
        content_type=content_type,
        bytes=len(data),
    )
    return AnnouncementImageUploadResponse(id=row.id)


def core_announcement_limit() -> int:
    return image_storage.MAX_ANNOUNCEMENT_IMAGE_BYTES // (1024 * 1024)
