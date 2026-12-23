"""Public page-view beacon for the admin traffic counter.

Only writes are public. The diagnostics reads live behind the admin role on
`/admin/dashboard-stats`.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from crud.db import get_db
from schemas.request_models import VisitRequest
import core.telemetry

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


@router.post("/visit", status_code=status.HTTP_204_NO_CONTENT)
def record_visit(
    payload: VisitRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Count one page view. Always 204, so a blocked bot cannot probe the filter.

    No Turnstile or bearer token: this runs on every navigation, including the public
    login and program pages. nginx's general request limit bounds abuse, and payload
    validation plus the bot filter keep the rows cheap.
    """
    core.telemetry.record_visit(
        db,
        payload.visitorId,
        payload.path,
        request.headers.get("user-agent", ""),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
