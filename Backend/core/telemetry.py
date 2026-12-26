"""Usage telemetry: page-view and login events for the admin Diagnostics tab.

Two writes and one read:

* `record_visit` inserts one page-view row for a browser beacon. It is intentionally
  forgiving: bots, admin pages, malformed ids and database failures all return without
  raising, because analytics must never interfere with the app or with login.
* `record_login` inserts one login row in the caller's transaction. Called from
  `_start_session` for real logins; registration's automatic sign-in is deliberately not
  counted.
* `summary` aggregates totals and the last 14 days in a caller-chosen IANA time zone.

All events are stored as naive UTC. Grouping into local days happens in PostgreSQL
(`timezone(...)`), which also means no Python tzdata is required in the image, and an
unknown zone is caught and reported as `UnknownTimeZone`.
"""

import hashlib
import hmac
import os
import re
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from crud.database_schema import WebEvent
from crud.db import utcnow

VISITOR_ID_MAX = 100
VISIT_PATH_MAX = 200
REPORT_DAYS = 14

# A coarse filter for crawlers and link previewers. Real browsers do not match these, and
# a bot that lies is better treated as a visitor than fought with captchas on a write-only
# beacon.
_BOT_PATTERN = re.compile(r"bot|crawler|spider|slurp|headless", re.IGNORECASE)


class UnknownTimeZone(ValueError):
    """The requested reporting time zone is not one PostgreSQL recognises."""


def _visitor_hash(visitor_id: str, day: date) -> str:
    """A per-day, salted fingerprint of the browser's random visitor id."""
    salt = os.getenv("ANALYTICS_SALT", "").encode()
    message = f"{day.isoformat()}:{visitor_id}".encode()
    return hmac.new(salt, message, hashlib.sha256).hexdigest()


def _trackable_path(path: str) -> bool:
    """Whether a route is a page view we count (admin pages are excluded)."""
    return (
        bool(path)
        and path.startswith("/")
        and not path.startswith("/admin")
        and not path.startswith("/api")
    )


def record_visit(db: Session, visitor_id: str, path: str, user_agent: str = "") -> bool:
    """Insert one page-view event; return whether it was recorded."""
    if (
        not visitor_id
        or len(visitor_id) > VISITOR_ID_MAX
        or len(path) > VISIT_PATH_MAX
        or not _trackable_path(path)
        or (user_agent and _BOT_PATTERN.search(user_agent))
    ):
        return False

    moment = utcnow()
    event = WebEvent(
        kind="visit",
        occurred_at=moment,
        visitor_hash=_visitor_hash(visitor_id, moment.date()),
        path=path,
    )
    try:
        db.add(event)
        db.commit()
    except SQLAlchemyError:
        # A missing table (deploy before the migration ran) or a transient database error
        # must not turn a page navigation into an error; the client ignores the response
        # anyway.
        db.rollback()
        return False
    return True


def record_login(db: Session, role: str, method: str) -> None:
    """Add one login event to the caller's transaction, without committing.

    The savepoint isolates a telemetry failure (for example the table missing after an
    incomplete deploy) so it cannot roll back the session row the login is creating.
    """
    try:
        with db.begin_nested():
            db.add(
                WebEvent(kind="login", occurred_at=utcnow(), role=role, method=method)
            )
    except SQLAlchemyError:
        pass


def _local_day(time_zone: str):
    """SQL expression: when an event happened, as a local calendar day."""
    # occurred_at is naive UTC; the first timezone() interprets it as UTC and yields a
    # timestamptz, the second converts that instant to wall time in the requested zone.
    return func.date(func.timezone(time_zone, func.timezone("UTC", WebEvent.occurred_at)))


def summary(db: Session, time_zone: str = "UTC", days: int = REPORT_DAYS) -> dict:
    """Totals plus one row per local day for the requested time zone.

    Returns the shape of `TrafficStats`, with dates as ISO strings. The daily list runs
    oldest first and always has exactly `days` entries, zero-filled.
    """
    today_expression = func.date(func.timezone(time_zone, func.now()))
    try:
        # A SAVEPOINT makes an invalid zone name (which aborts the PostgreSQL transaction)
        # something this function can recover from, instead of poisoning the request's
        # session or requiring a separate connection just for validation.
        with db.begin_nested():
            today = db.execute(select(today_expression)).scalar_one()
    except SQLAlchemyError as exc:
        raise UnknownTimeZone(time_zone) from exc

    first_day = today - timedelta(days=days - 1)
    local_day = _local_day(time_zone)

    try:
        visit_rows = db.execute(
            select(
                local_day.label("day"),
                func.count(),
                func.count(func.distinct(WebEvent.visitor_hash)),
            )
            .where(WebEvent.kind == "visit", local_day >= first_day)
            .group_by(local_day)
        ).all()
        login_rows = db.execute(
            select(local_day.label("day"), func.count())
            .where(WebEvent.kind == "login", local_day >= first_day)
            .group_by(local_day)
        ).all()
        totals = dict(
            db.execute(select(WebEvent.kind, func.count()).group_by(WebEvent.kind)).all()
        )
    except SQLAlchemyError:
        # Usually the table is missing because the migrations were not run after upgrading.
        # Show zeroes rather than failing the whole diagnostics dashboard, which answers
        # many more questions than traffic does.
        db.rollback()
        visit_rows, login_rows, totals = [], [], {}

    visits_by_day = {day: (visits, uniques) for day, visits, uniques in visit_rows}
    logins_by_day = {day: logins for day, logins in login_rows}

    daily = []
    for offset in range(days):
        day = first_day + timedelta(days=offset)
        visits, uniques = visits_by_day.get(day, (0, 0))
        daily.append(
            {
                "date": day.isoformat(),
                "visits": visits,
                "uniqueVisitors": uniques,
                "logins": logins_by_day.get(day, 0),
            }
        )

    today_row = daily[-1]
    return {
        "timeZone": time_zone,
        "totalVisits": totals.get("visit", 0),
        "totalLogins": totals.get("login", 0),
        "visitsToday": today_row["visits"],
        "uniqueVisitorsToday": today_row["uniqueVisitors"],
        "loginsToday": today_row["logins"],
        "daily": daily,
    }
