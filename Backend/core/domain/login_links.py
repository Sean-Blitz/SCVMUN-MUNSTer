"""The buttons at the top of the login screen.

The login screen is public, so ``list_login_links`` is read by the anonymous
``GET /conference/links`` route. The admin Displays tab reads the same list through the
overview snapshot and edits a button's destination with ``PATCH /admin/login-links/{id}``.
The seeded "Main Website" row is the first consumer; a future event-program page can be
another row pointing at a same-site path such as ``/program``.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

import core.audit
from core.domain import urls
from core.domain.errors import EmptyLoginLinkLabel, InvalidUrl, LoginLinkNotFound
from crud.database_schema import LoginLink
from schemas.response_models import LoginLinkEntry, LoginLinkListResponse


def list_login_links(db: Session) -> LoginLinkListResponse:
    """Every button, in the order it should appear on the login screen."""
    rows = db.scalars(
        select(LoginLink).order_by(LoginLink.position, LoginLink.id)
    ).all()
    return LoginLinkListResponse(
        links=[LoginLinkEntry.model_validate(row) for row in rows]
    )


def update_login_link(
    db: Session, link_id: int, *, changes: dict, actor: str
) -> LoginLinkEntry:
    """Edit one button's label or destination (or both)."""
    link = db.get(LoginLink, link_id)
    if link is None:
        raise LoginLinkNotFound(link_id)

    label = link.label
    if "label" in changes:
        label = (changes["label"] or "").strip()
        if not label:
            raise EmptyLoginLinkLabel()

    url = link.url
    if "url" in changes:
        cleaned = urls.validate_link_url(changes["url"])
        if cleaned is None:
            raise InvalidUrl()
        url = cleaned

    link.label = label
    link.url = url
    db.commit()
    db.refresh(link)

    core.audit.business(
        "login_link.edited",
        actor=actor,
        id=link.id,
        label=link.label,
        url=link.url,
    )
    return LoginLinkEntry.model_validate(link)
