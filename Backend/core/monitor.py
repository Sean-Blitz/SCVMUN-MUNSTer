"""External availability monitoring for the published web entrypoints.

The API being alive is not the same thing as the site being reachable. The monitor therefore
runs as its own container (the `monitor` service in compose.yaml), not inside the API: the
API staying up while Caddy, TLS, or the published ports are down is exactly the outage the
dashboard must not hide.

Every cycle it probes the URLs in `MONITOR_TARGETS`. In the Compose deployment those are the
host-published HTTP and HTTPS ports, both requested at `/healthz`, which Caddy load-balances
across the API replicas. That endpoint checks the database, so a healthy cycle means Caddy,
at least one API replica and database all answered through the public ports. A beat is
written only when every target answers; an outage is inferred from the gap between successful
beats, because nothing can report an outage while the host itself is down.

    LOG_DIR/heartbeat.log     the last few successful beats, trimmed - used only to answer
                              "when was the last success?" so it never grows.
    LOG_DIR/downtime.log      one line per detected outage, appended and never trimmed.
                              Outages are rare, so this stays tiny, and it is the file the
                              admin dashboard and public Site Status read for their
                              "past 30 days" reports. Deriving the report from
                              heartbeat.log instead would lose an incident a few beats after
                              it ended.
    LOG_DIR/monitor.liveness  the end of the latest probe loop, healthy or not. The monitor
                              container's healthcheck reads its mtime, so a site being down
                              (no beats) is not mistaken for a dead monitor process.

An outage is inferred, not observed: when the host is down nothing runs. The evidence is the
gap between successful probes, and the record says when the last success was and when the
first success afterwards arrived. The threshold is two intervals, so one missed probe is a
hiccup, not an outage. The first success after startup is labelled `monitoring restarted`
(the monitor was not running, so the site's state during that window is unknown); a gap
found mid-run is labelled `site unreachable` (the probes were failing while it ran).

Timestamps here are ISO-8601 with an explicit offset rather than the naive UTC the database
columns use. These files are read by a human and by this module only, so the ambiguity is
worth paying a few bytes to avoid.
"""

import http.client
import os
import ssl
import time
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Generator, TextIO

from core.audit import log_dir

try:  # POSIX. On a platform without flock the lock degrades to a no-op (see _exclusive).
    import fcntl
except ImportError:  # pragma: no cover - Windows only
    fcntl = None  # type: ignore[assignment]

HEARTBEAT_FILE = "heartbeat.log"
DOWNTIME_FILE = "downtime.log"
LIVENESS_FILE = "monitor.liveness"

TARGETS_ENV = "MONITOR_TARGETS"
DEFAULT_TARGETS = (
    "http://127.0.0.1:80/healthz",
    "https://127.0.0.1:443/healthz",
)

# How often to probe, and how long a gap has to be before it counts as downtime. The
# threshold is two intervals: one missed probe is a hiccup, two is an outage.
HEARTBEAT_SECONDS = 30.0
GAP_THRESHOLD_SECONDS = 60.0

# A probe that has not answered in this long is a failure. The monitor runs one cycle at a
# time, so a target that hangs delays the next cycle but cannot stall the loop forever.
PROBE_TIMEOUT_SECONDS = 5.0

# Only the last few beats are kept: gap detection reads the final line and nothing else.
KEEP_BEATS = 5

# The availability report looks back this many days. The log itself is never trimmed, so
# this is a read horizon rather than a retention limit.
DEFAULT_REPORT_DAYS = 30

# A gap this large is a clock jump (NTP stepping, a restored snapshot), not an outage, and
# recording a three-week downtime would poison the dashboard.
MAX_PLAUSIBLE_GAP = timedelta(days=30)


@dataclass(frozen=True)
class Outage:
    """One detected outage, as recorded in downtime.log."""

    start: datetime
    end: datetime
    reason: str
    line: int  # 1-based line number, stable across requests, used as the dashboard id

    @property
    def duration(self) -> timedelta:
        return self.end - self.start


def heartbeat_path() -> Path:
    return log_dir() / HEARTBEAT_FILE


def downtime_path() -> Path:
    return log_dir() / DOWNTIME_FILE


def liveness_path() -> Path:
    return log_dir() / LIVENESS_FILE


def monitored_targets() -> tuple[str, ...]:
    """The URLs this monitor probes, from `MONITOR_TARGETS` or the defaults.

    A deployment can point this at its own public URLs; the Compose service points it at the
    host-published ports (the ones Docker exposes), which is what outside traffic reaches.
    Empty entries are ignored so a trailing comma is harmless.
    """
    raw = os.getenv(TARGETS_ENV, "")
    targets = tuple(url.strip() for url in raw.split(",") if url.strip())
    return targets or DEFAULT_TARGETS


@contextmanager
def _exclusive(path: Path) -> Generator[TextIO]:
    """Hold an exclusive lock on `path` while reading and rewriting it.

    Every writer and reader of the heartbeat/downtime files has to be kept apart; the trim
    step rewrites heartbeat.log. The same handle is used to read, truncate and rewrite -
    rather than writing a temporary file and renaming it - because swapping the inode would
    leave the lock guarding a file nobody writes to any more.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, "a+", encoding="utf-8")
    try:
        if fcntl is not None:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield handle
    finally:
        if fcntl is not None:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        handle.close()


def _stamp(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds")


def _parse(moment: str) -> datetime | None:
    """Read a stamp back, tolerating a line that was hand-edited or truncated."""
    try:
        parsed = datetime.fromisoformat(moment)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)


def record_outage(start: datetime, end: datetime, reason: str) -> None:
    """Append one outage to downtime.log."""
    with _exclusive(downtime_path()) as handle:
        handle.seek(0, os.SEEK_END)
        handle.write(f"{_stamp(start)} {_stamp(end)} {reason}\n")


def probe_url(url: str, timeout: float = PROBE_TIMEOUT_SECONDS) -> bool:
    """True when `url` answers with a 2xx response within `timeout`.

    The TLS context deliberately does not verify the certificate: the monitor connects to
    the host-published port by loopback, while the certificate names the public hostname.
    A TLS handshake failure still fails the probe. Certificate expiry is the web container
    healthcheck's separate job (see Frontend/Dockerfile).
    """
    context = None
    if url.lower().startswith("https://"):
        context = ssl.create_default_context()
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE

    try:
        with urllib.request.urlopen(url, timeout=timeout, context=context) as response:
            return 200 <= response.status < 300
    except (OSError, ValueError, http.client.HTTPException):
        # Connection refused/reset, DNS failure, TLS failure, timeout, a malformed response,
        # or a non-2xx response (which urllib raises as HTTPError) all mean the endpoint is
        # not healthy.
        return False


def targets_reachable(targets: tuple[str, ...] | None = None) -> bool:
    """True only when every monitored target answers. Both published ports are required."""
    urls = monitored_targets() if targets is None else targets
    return all(probe_url(url) for url in urls)


def _mark_liveness(moment: datetime) -> None:
    """Record that a probe cycle finished, whether or not the site was reachable."""
    try:
        path = liveness_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{_stamp(moment)}\n", encoding="utf-8")
    except OSError:
        # The Docker healthcheck will notice, but this swallow keeps a full disk from taking
        # the monitor loop down.
        pass


def beat(*, startup: bool = False, now: datetime | None = None) -> datetime | None:
    """Record one successful probe, and record an outage if the previous beat is too old.

    Returns the beat's timestamp, or None when nothing was written because another monitor
    process beat within the last half-interval. `startup` marks the first probe attempt
    after the process started, which is what distinguishes a monitor restart from probes
    failing while the monitor was running.
    """
    moment = now or datetime.now(timezone.utc)

    with _exclusive(heartbeat_path()) as handle:
        handle.seek(0)
        beats = [line.strip() for line in handle if line.strip()]

        last = _parse(beats[-1]) if beats else None

        # Duplicate monitor processes feeding one file would shorten its useful lookback for
        # no gain. A single deployment runs one, but this is cheap protection.
        if last is not None and (moment - last).total_seconds() < HEARTBEAT_SECONDS / 2:
            return None

        if last is not None:
            gap = moment - last
            if GAP_THRESHOLD_SECONDS <= gap.total_seconds() <= MAX_PLAUSIBLE_GAP.total_seconds():
                record_outage(
                    last,
                    moment,
                    "monitoring restarted" if startup else "site unreachable",
                )

        beats.append(_stamp(moment))
        handle.seek(0)
        handle.truncate()
        handle.write("\n".join(beats[-KEEP_BEATS:]) + "\n")

    return moment


def check_once(*, startup: bool = False, now: datetime | None = None) -> bool:
    """Probe every target once, mark liveness, and record a beat on success.

    Exposed separately from the loop so tests can drive a cycle without sleeping.
    """
    moment = now or datetime.now(timezone.utc)
    healthy = targets_reachable()
    _mark_liveness(moment)
    if healthy:
        beat(startup=startup, now=moment)
    return healthy


def run_forever(interval: float = HEARTBEAT_SECONDS) -> None:
    """Probe forever, once per interval. This is what the monitor container runs."""
    first = True
    while True:
        try:
            check_once(startup=first)
        except Exception:
            # A monitor that can take the site down is worse than no monitor. Note this
            # swallows everything on purpose, including a full disk.
            pass
        first = False
        time.sleep(interval)


def outages_between(
    window_start: datetime, window_end: datetime
) -> list[Outage]:
    """Outages whose recorded interval overlaps `[window_start, window_end)`, newest first.

    The overlap rule matters at the edge of a report: an outage that began just before the
    window but continued into it is still part of the window. An outage that ended exactly
    at `window_start` has no overlap and is excluded.

    A missing or unreadable file is not an error: it means nothing has been recorded, which
    is what a fresh install looks like and what the dashboard renders as "No downtime".
    """
    try:
        lines = downtime_path().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []

    outages: list[Outage] = []

    for index, line in enumerate(lines, start=1):
        parts = line.split(maxsplit=2)
        if len(parts) < 3:
            continue
        start, end = _parse(parts[0]), _parse(parts[1])
        if start is None or end is None:
            continue
        # Interval overlap. A zero-length record at either boundary is not an outage in
        # the window.
        if end <= window_start or start >= window_end:
            continue
        outages.append(Outage(start=start, end=end, reason=parts[2].strip(), line=index))

    return list(reversed(outages))


def recent_outages(
    days: int = DEFAULT_REPORT_DAYS, *, now: datetime | None = None
) -> list[Outage]:
    """Outages overlapping the last `days` days, newest first.

    `now` is injectable so tests can pin a window without patching the clock. The log is
    UTC-stamped, so callers passing an aware instant get the same comparison semantics.
    """
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return outages_between(moment - timedelta(days=days), moment)


if __name__ == "__main__":
    run_forever()
