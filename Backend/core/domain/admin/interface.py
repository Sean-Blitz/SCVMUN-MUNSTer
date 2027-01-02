"""Admin interface data: dashboard stats and the three exports.

This is the "interface" side of the admin area rather than a business domain: what the
dashboard shows about the server, and the files an administrator downloads. It still
follows the same three rules as the other domain modules - no FastAPI/Starlette/`API.*`
imports, data in and data out (`dict`/models/`Path`/text, never a `Response`), and
`core.domain.errors` for failures.
"""

import base64
import csv
import io
import json
import os
import shutil
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

import core.audit
import core.telemetry
from core.domain import downtime as downtime_domain
from crud.database_schema import Base, Committees, Delegates
from schemas.response_models import (
    AdminDashboardStatsResponse,
    CommitteeCount,
    DowntimeEvent,
    StorageUsage,
    TrafficStats,
)

# The volume whose capacity the dashboard reports: the whole filesystem the application
# (container included) is running on. Point STORAGE_PATH at a data volume to report that
# instead, if uploads live somewhere with its own budget.
STORAGE_PATH = os.getenv("STORAGE_PATH", "/")


def _gib(value: int) -> float:
    """Bytes as GiB to one decimal, matching what `df -h` reports."""
    return round(value / (1024**3), 1)


def _display_time(moment: datetime) -> str:
    """A downtime timestamp for the dashboard, in UTC and saying so.

    The file records UTC and the server has no idea which timezone the browser is in, so
    an unqualified "05:26" would be quietly wrong for anyone outside it.
    """
    utc = moment.astimezone(timezone.utc)
    return f"{utc.strftime('%b')} {utc.day}, {utc.strftime('%H:%M')} UTC"


def _display_duration(length: timedelta) -> str:
    """A downtime duration, at most two units: "45s", "12m 30s", "3h 12m", "2d 4h"."""
    seconds = int(length.total_seconds())
    if seconds < 60:
        return f"{seconds}s"

    minutes, seconds = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes}m {seconds}s"

    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return f"{hours}h {minutes}m"

    days, hours = divmod(hours, 24)
    return f"{days}d {hours}h"


# --- Dashboard stats (§8.1) -------------------------------------------------------------


def get_dashboard_stats(
    db: Session, time_zone: str = "UTC"
) -> AdminDashboardStatsResponse:
    """Delegate distribution, storage, downtime, traffic and login counts.

    Storage is the filesystem the app runs on (`STORAGE_PATH`), as used/total GiB.

    `downtimeEvents` comes from the availability monitor through the shared
    `core.domain.downtime` report: outages are inferred from gaps between successful
    probes of the published HTTP and HTTPS entrypoints, because nothing can report an outage
    while the host is down. The list covers the last 30 days, newest first. Each event
    carries both the legacy UTC display strings and canonical ISO instants plus
    `durationSeconds`, so the admin and public views can group the exact same records into
    local days. An empty list is meaningful: it renders the "No downtime" message, which is
    also what a fresh install shows.

    The delegate counts are counts of *people*: a committee with the `double_delegation`
    setting stores one row per pair sharing a sign-in, so each of its rows counts as two.
    """
    counts = db.execute(
        select(Delegates.committee, func.count(), Committees.double_delegation)
        .join(Committees, Committees.committee_name == Delegates.committee)
        .group_by(Delegates.committee, Committees.double_delegation)
        .order_by(Delegates.committee)
    ).all()

    # A double-delegation committee stores one row per *pair* of delegates (they share a
    # sign-in), so its count is doubled to report the number of people. `totalDelegates` is
    # the sum of those weighted counts rather than a separate raw count, so the badge and the
    # total can never disagree.
    committee_counts = [
        CommitteeCount(
            committee=committee,
            count=count * (2 if doubled else 1),
            doubleDelegation=bool(doubled),
        )
        for committee, count, doubled in counts
    ]
    total_delegates = sum(entry.count for entry in committee_counts)

    try:
        usage = shutil.disk_usage(STORAGE_PATH)
    except OSError:
        # An unreadable path is a configuration mistake, not a reason to fail the whole
        # dashboard: report an empty bar rather than a 500.
        storage = StorageUsage(usedGb=0.0, totalGb=0.0)
    else:
        storage = StorageUsage(usedGb=_gib(usage.used), totalGb=_gib(usage.total))

    downtime_report = downtime_domain.get_report(time_zone="UTC")

    return AdminDashboardStatsResponse(
        totalDelegates=total_delegates,
        committeeCounts=committee_counts,
        storage=storage,
        downtimeEvents=[
            DowntimeEvent(
                id=outage.line,
                startTime=_display_time(outage.start),
                endTime=_display_time(outage.end),
                duration=_display_duration(outage.duration),
                reason=outage.reason,
                startIso=downtime_domain.iso_instant(outage.start),
                endIso=downtime_domain.iso_instant(outage.end),
                durationSeconds=int(outage.duration.total_seconds()),
            )
            for outage in downtime_report.outages
        ],
        traffic=TrafficStats(
            **core.telemetry.summary(db, time_zone=time_zone)
        ),
    )


# --- Exports (§8.2) ---------------------------------------------------------------------


def log_file(kind: str) -> Path | None:
    """The audit log for `kind`, or None when it has never been written.

    None is a real answer - "nothing has happened yet" - and the endpoint turns it into an
    empty download rather than an error, because the frontend saves whatever bytes arrive.
    """
    path = core.audit.log_path(kind)
    return path if path.is_file() else None


# The characters a spreadsheet treats as the start of a formula. Tab/newline are included
# because some importers strip them before deciding; prefixing makes the cell literal text.
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n")


def _escape_spreadsheet_formula(text: str) -> str:
    """Neutralise a cell that a spreadsheet would otherwise execute."""
    if text[:1] in _FORMULA_PREFIXES:
        return "'" + text
    # Importers may trim leading whitespace before checking for a formula.
    if text.lstrip()[:1] in ("=", "+", "-", "@"):
        return "'" + text
    return text


def _csv_cell(value: Any) -> Any:
    """Render one database value as a CSV cell.

    Timestamps are naive UTC in the database, so they go out ISO-8601 with an explicit
    offset rather than as a bare local-looking string; JSONB becomes compact JSON in one
    cell; NULL becomes an empty cell, which is the CSV convention.

    Text that a spreadsheet would evaluate as a formula is prefixed with an apostrophe.
    This matters because people choose values that reach this export, and an admin may
    open the CSV in Excel. Waiver-signature answers and names are now ciphertext (see
    ``core.waiver_crypto``), but the same rule still protects every other text column.
    Binary columns (the encrypted waiver payloads and wrapped keys) are base64 encoded so
    the dump is mechanical to restore rather than a Python ``b'...'`` repr.
    """
    if value is None:
        return ""
    if isinstance(value, datetime):
        return _escape_spreadsheet_formula(
            value.replace(tzinfo=timezone.utc).isoformat(sep=" ", timespec="seconds")
        )
    if isinstance(value, (dict, list)):
        # sort_keys so two exports of the same database are byte-identical.
        return _escape_spreadsheet_formula(
            json.dumps(value, separators=(",", ":"), sort_keys=True, default=str)
        )
    if isinstance(value, (bytes, bytearray, memoryview)):
        return "base64:" + base64.b64encode(bytes(value)).decode("ascii")
    if isinstance(value, str):
        return _escape_spreadsheet_formula(value)
    return value


@dataclass(frozen=True)
class CsvExport:
    """A finished export, with the counts the download route records in the audit log."""

    payload: str
    tables: int
    rows: int


def database_csv(db: Session) -> CsvExport:
    """Every table as one CSV document, with the table and row counts.

    A `# <table>` marker row per table, then its column headers, then its rows, with a blank
    line between tables. The `#` keeps a marker distinguishable from a header row of a
    one-column table such as `committees`.

    The columns come from SQLAlchemy's metadata and the rows from `select(table)`, so a new
    column or table appears in the export without anyone maintaining a list here. Tables are
    written in dependency order and each table's rows by primary key, so two exports of an
    unchanged database are byte-identical.

    This is a full dump: `accounts.password_hash`, `accounts.identifier` (the access codes)
    and `sessions.token_hash` are included verbatim, because an export that quietly redacted
    them would be useless for a backup. The file is therefore as sensitive as the database,
    and the caller records the download in the technical log.

    The UTF-8 BOM is prepended here rather than in the endpoint: it is what makes Excel open
    the file as UTF-8 (accents in names); Sheets strips it. Without it, "José" arrives as
    mojibake on Windows.
    """
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")

    tables = Base.metadata.sorted_tables
    written = 0

    for table in tables:
        writer.writerow([f"# {table.name}"])
        writer.writerow([column.name for column in table.columns])

        for row in db.execute(select(table).order_by(*table.primary_key.columns)).all():
            writer.writerow([_csv_cell(value) for value in row])
            written += 1

        writer.writerow([])

    return CsvExport(payload="\ufeff" + buffer.getvalue(), tables=len(tables), rows=written)
