"""Use cases for the Event Program page and its admin editor.

The page's text is one JSONB document (`program_content`, singleton id 1). Its images are
separate rows (`program_images`) whose bytes live on disk via `core.program_images`; the
document stores only the image id and alt text. Reads resolve those ids to public URLs, and
a save validates every reference before replacing the document.

No FastAPI/Starlette imports belong here. The endpoint layer translates the domain errors
below into status codes.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

import core.audit
import core.program_images as image_storage
from core.domain import urls as url_domain
from core.domain.errors import (
    ProgramImageInUse,
    ProgramImageNotFound,
    ProgramImageReferenceMissing,
    ProgramImageStorageFailed,
    ProgramImageTooLarge,
    ProgramImageTypeNotAllowed,
)
from core.domain.program_defaults import default_program_content
from crud.database_schema import ProgramContent, ProgramImage as ProgramImageRow
from crud.db import utcnow
from schemas.request_models import ProgramContentRequest
from schemas.response_models import (
    ProgramImage,
    ProgramNotReleasedResponse,
    ProgramResponse,
)

CONTENT_ROW_ID = 1
PROGRAM_IMAGE_URL = "/api/program/images/{image_id}"


@dataclass(frozen=True)
class ProgramImageFile:
    """An uploaded image's bytes, resolved but not yet turned into a response."""

    path: Path
    content_type: str


# ---------------------------------------------------------------------------
# Internal document helpers
# ---------------------------------------------------------------------------


def _is_image_ref(node: Any) -> bool:
    """Whether a value is one of the document's `{id, alt}` image references."""
    return (
        isinstance(node, dict)
        and "id" in node
        and set(node) <= {"id", "alt"}
        and isinstance(node.get("id"), int)
        and not isinstance(node.get("id"), bool)
    )


def _collect_image_ids(node: Any) -> set[int]:
    """Every image id referenced anywhere in a program document."""
    if _is_image_ref(node):
        return {node["id"]}
    if isinstance(node, dict):
        found: set[int] = set()
        for value in node.values():
            found.update(_collect_image_ids(value))
        return found
    if isinstance(node, list):
        found = set()
        for value in node:
            found.update(_collect_image_ids(value))
        return found
    return set()


def _merge_defaults(default: Any, stored: Any) -> Any:
    """Fill missing object keys from the default document.

    A field added to the program model in a later release therefore appears on an older
    stored document without a migration, while every value the admin has saved remains as
    it was. Lists are treated as a whole because their order and contents are the admin's.
    """
    if isinstance(default, dict) and isinstance(stored, dict):
        merged = {
            key: _merge_defaults(value, stored[key]) if key in stored else value
            for key, value in default.items()
        }
        merged.update({key: value for key, value in stored.items() if key not in default})
        return merged
    if stored is None and default is not None:
        return default
    return stored


def _stored_document(db: Session) -> dict:
    """The saved document, with missing keys filled from the current defaults."""
    row = db.get(ProgramContent, CONTENT_ROW_ID)
    if row is None or not row.content:
        return default_program_content()
    return _merge_defaults(default_program_content(), row.content)


def _images_by_id(db: Session, image_ids: set[int]) -> dict[int, ProgramImageRow]:
    if not image_ids:
        return {}
    rows = db.scalars(
        select(ProgramImageRow).where(ProgramImageRow.id.in_(image_ids))
    ).all()
    return {row.id: row for row in rows}


def _resolve_document(node: Any, images: dict[int, ProgramImageRow]) -> Any:
    """Turn stored `{id, alt}` image references into the public response shape.

    A reference whose row is gone resolves to null rather than failing the whole page: a
    deleted image or an interrupted restore leaves a page with one fewer picture, not a 500.
    """
    if _is_image_ref(node):
        row = images.get(node["id"])
        if row is None:
            return None
        return ProgramImage(
            id=row.id,
            url=PROGRAM_IMAGE_URL.format(image_id=row.id),
            alt=node.get("alt", ""),
        )
    if isinstance(node, dict):
        return {key: _resolve_document(value, images) for key, value in node.items()}
    if isinstance(node, list):
        return [_resolve_document(value, images) for value in node]
    return node


def _response(db: Session, document: dict | None = None) -> ProgramResponse:
    row = db.get(ProgramContent, CONTENT_ROW_ID)
    if document is not None:
        content = document
    elif row is None or not row.content:
        content = default_program_content()
    else:
        content = _merge_defaults(default_program_content(), row.content)
    images = _images_by_id(db, _collect_image_ids(content))
    resolved = _resolve_document(content, images)
    resolved["released"] = True if row is None else bool(row.released)
    return ProgramResponse.model_validate(resolved)


def get_program(db: Session) -> ProgramResponse:
    """The admin read, and the public read while the program is released."""
    return _response(db)


def is_program_released(db: Session) -> bool:
    """Whether Admin -> Event Program's "Display program" switch is on.

    A database that has never saved the program has no row, and that state keeps the
    previous behaviour: the default document is visible.
    """
    row = db.get(ProgramContent, CONTENT_ROW_ID)
    return True if row is None else bool(row.released)


def get_public_program(db: Session) -> ProgramResponse | ProgramNotReleasedResponse:
    """What GET /api/program returns: the document, or the short not-released notice."""
    if not is_program_released(db):
        return ProgramNotReleasedResponse()
    return get_program(db)


def get_program_image_file(db: Session, image_id: int) -> ProgramImageFile:
    """Resolve an uploaded image's file, or explain that it is not there."""
    row = db.get(ProgramImageRow, image_id)
    if row is None:
        raise ProgramImageNotFound(image_id)
    try:
        path = image_storage.image_path(row.file_name)
    except ValueError:
        raise ProgramImageNotFound(image_id) from None
    if not path.is_file():
        raise ProgramImageNotFound(image_id)
    return ProgramImageFile(path=path, content_type=row.content_type)


# ---------------------------------------------------------------------------
# Admin writes
# ---------------------------------------------------------------------------


def set_program_released(db: Session, released: bool, *, actor: str) -> bool:
    """Flip the public Display program switch, creating the row if needed.

    This is deliberately separate from `save_program`: visibility is an operational
    switch, not part of the content document, and changing it must not rewrite or discard
    an editor's unsaved text.
    """
    row = db.get(ProgramContent, CONTENT_ROW_ID)
    if row is None:
        row = ProgramContent(id=CONTENT_ROW_ID, content=default_program_content())
        db.add(row)
    elif not row.content:
        row.content = default_program_content()

    row.released = bool(released)
    row.updated_at = utcnow()
    row.updated_by = actor
    db.commit()

    core.audit.business("program.release_changed", actor=actor, released=bool(released))
    return bool(released)


def save_program(db: Session, payload: ProgramContentRequest, *, actor: str) -> ProgramResponse:
    """Save the whole document after checking every image reference still exists.

    Images that were referenced by the old saved document but are absent from the new one
    are deleted after the new document commits. This is what makes "remove this image and
    save" remove the actual file; a persisted image is not deleted by the editor's local
    remove button before the save, so a cancelled edit can put it back.
    """
    old_document = _stored_document(db)
    new_document = payload.model_dump()

    map_items = (
        new_document["restaurants"]["items"]
        + new_document["committeeMap"]["committees"]
    )
    for item in map_items:
        if item["pingUrl"].strip():
            item["pingUrl"] = url_domain.validate_http_url(item["pingUrl"]) or ""

    new_ids = _collect_image_ids(new_document)
    if new_ids:
        existing_ids = set(
            db.scalars(
                select(ProgramImageRow.id).where(ProgramImageRow.id.in_(new_ids))
            ).all()
        )
        missing = tuple(sorted(new_ids - existing_ids))
        if missing:
            raise ProgramImageReferenceMissing(missing)

    row = db.get(ProgramContent, CONTENT_ROW_ID)
    if row is None:
        row = ProgramContent(id=CONTENT_ROW_ID)
        db.add(row)
    row.content = new_document
    row.updated_at = utcnow()
    row.updated_by = actor
    db.commit()

    # A removed image is no longer referenced by the saved document, so its row and file
    # can go. The file delete is deliberately after the commit: a failed unlink must not
    # roll back the new content, and a leftover file is harmless.
    removed_ids = _collect_image_ids(old_document) - new_ids
    _delete_image_rows(db, removed_ids)

    core.audit.business(
        "program.updated",
        actor=actor,
        images=len(new_ids),
    )
    return _response(db, new_document)


def _delete_image_rows(db: Session, image_ids: set[int]) -> None:
    """Delete image rows (and then their files) for the ids given, best-effort."""
    if not image_ids:
        return
    rows = db.scalars(
        select(ProgramImageRow).where(ProgramImageRow.id.in_(image_ids))
    ).all()
    if not rows:
        return
    file_names = [row.file_name for row in rows]
    for row in rows:
        db.delete(row)
    db.commit()
    for file_name in file_names:
        image_storage.delete_image(file_name)


def upload_program_image(
    db: Session,
    *,
    data: bytes,
    original_name: str,
    actor: str,
) -> ProgramImage:
    """Validate and store one image, returning the reference the editor should use."""
    if len(data) > image_storage.MAX_PROGRAM_IMAGE_BYTES:
        raise ProgramImageTooLarge(image_storage.MAX_PROGRAM_IMAGE_BYTES // (1024 * 1024))

    content_type = image_storage.sniff_image_type(data)
    if content_type is None:
        raise ProgramImageTypeNotAllowed()

    file_name = image_storage.new_image_name(content_type)
    try:
        image_storage.save_image(file_name, data)
    except OSError:
        raise ProgramImageStorageFailed() from None

    row = ProgramImageRow(
        file_name=file_name,
        original_name=Path(original_name or "image").name[:300] or "image",
        content_type=content_type,
        size_bytes=len(data),
    )
    db.add(row)
    try:
        db.commit()
    except Exception:
        db.rollback()
        image_storage.delete_image(file_name)
        raise

    core.audit.business(
        "program.image_uploaded",
        actor=actor,
        id=row.id,
        content_type=content_type,
        bytes=len(data),
    )
    return ProgramImage(id=row.id, url=PROGRAM_IMAGE_URL.format(image_id=row.id), alt="")


def delete_program_image(db: Session, image_id: int, *, actor: str) -> None:
    """Delete an unreferenced image. A saved document referencing it is a refusal, not a
    silent content change: the editor removes the reference and saves instead."""
    row = db.get(ProgramImageRow, image_id)
    if row is None:
        raise ProgramImageNotFound(image_id)

    if image_id in _collect_image_ids(_stored_document(db)):
        raise ProgramImageInUse(image_id)

    file_name = row.file_name
    db.delete(row)
    db.commit()
    image_storage.delete_image(file_name)

    core.audit.business("program.image_deleted", actor=actor, id=image_id)
