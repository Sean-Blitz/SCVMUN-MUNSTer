"""The availability report shared by the admin dashboard and the public Site Status page.

The monitor records outages, not day-by-day totals: an outage is written when the site
comes back, with the last successful beat and the first successful beat afterwards. This
module turns that log into the reporting window both views use, so "the admin board" and
"the public display" can never disagree about which incidents exist or how old the oldest
one may be.

Calendar days are resolved in a caller-chosen IANA time zone. The public page needs that:
its blocks are local days and an incident at 11:30 PM belongs to the local date the viewer
sees, not the UTC date. Admin can keep passing UTC and reformat the instants for its own
picker.
"""

from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import core.monitor
from core.domain import errors

# The display/read horizon, not a retention limit: downtime.log is never trimmed.
WINDOW_DAYS = core.monitor.DEFAULT_REPORT_DAYS


@dataclass(frozen=True)
class DowntimeReport:
    """One availability window and the monitor records that overlap it."""

    window_days: int
    time_zone: str
    window_start: datetime
    window_end: datetime
    outages: tuple[core.monitor.Outage, ...]


def get_report(
    time_zone: str = "UTC",
    *,
    days: int = WINDOW_DAYS,
    now: datetime | None = None,
) -> DowntimeReport:
    """Return the last `days` local calendar days ending today, as UTC-bounded instants.

    The window starts at local midnight on the first day and ends at `now`. Incidents whose
    interval overlaps that window are included, even when they began before the oldest day.
    Callers that draw day blocks clip those incidents to their local-day boundaries.

    `now` is injectable for tests. Naive values are treated as UTC, matching every other
    timestamp this application stores.
    """
    if days < 1:
        raise ValueError("days must be at least 1")

    try:
        zone = ZoneInfo(time_zone)
    except (ZoneInfoNotFoundError, ValueError):
        raise errors.UnknownTimeZone(time_zone) from None

    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    else:
        moment = moment.astimezone(timezone.utc)

    local_today = moment.astimezone(zone).date()
    first_day = local_today - timedelta(days=days - 1)
    window_start = datetime.combine(first_day, time.min, tzinfo=zone).astimezone(
        timezone.utc
    )

    return DowntimeReport(
        window_days=days,
        time_zone=time_zone,
        window_start=window_start,
        window_end=moment,
        outages=tuple(core.monitor.outages_between(window_start, moment)),
    )


def iso_instant(moment: datetime) -> str:
    """A UTC instant for JSON: second precision with an explicit offset."""
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds")
