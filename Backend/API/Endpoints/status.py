"""Public site availability for the login-screen Site Status view.

The admin diagnostics endpoint mixes downtime with delegate counts, storage and traffic, so
it cannot be opened to anonymous callers. This route publishes only the downtime window
and its incidents, and deliberately has no token or role dependency: it has to be readable
from the public login page.
"""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from core.domain import downtime as downtime_domain
from core.domain import errors as domain_errors
from schemas.response_models import (
    PublicDowntimeEvent,
    PublicDowntimeResponse,
)

router = APIRouter(prefix="/status", tags=["status"])


@router.get("/downtime", response_model=PublicDowntimeResponse)
def get_downtime_status(
    tz: Annotated[str, Query(max_length=64)] = "UTC",
) -> PublicDowntimeResponse:
    """Recorded outages in the last 30 local calendar days, newest first.

    `tz` is the IANA time zone whose calendar days the caller is displaying. The window
    starts at local midnight 29 days before "today" in that zone, so the oldest block is a
    complete day. Every incident overlapping that window is returned.
    """
    try:
        report = downtime_domain.get_report(time_zone=tz)
    except domain_errors.UnknownTimeZone:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unknown time zone.") from None

    return PublicDowntimeResponse(
        windowDays=report.window_days,
        timeZone=report.time_zone,
        windowStart=downtime_domain.iso_instant(report.window_start),
        windowEnd=downtime_domain.iso_instant(report.window_end),
        generatedAt=downtime_domain.iso_instant(report.window_end),
        events=[
            PublicDowntimeEvent(
                id=outage.line,
                startIso=downtime_domain.iso_instant(outage.start),
                endIso=downtime_domain.iso_instant(outage.end),
                durationSeconds=int(outage.duration.total_seconds()),
                reason=outage.reason,
            )
            for outage in report.outages
        ],
    )
