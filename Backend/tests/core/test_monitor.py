"""Tests for the external-reachability monitor (``core.monitor``).

The monitor replaced an in-API heartbeat, so the properties that matter are different:

* a beat is written only when *every* target answers with 2xx - a single unreachable port is
  downtime;
* what counts as unreachable is the published HTTP/HTTPS entrypoint, whose ``/healthz`` goes
  through Caddy to at least one API replica and the database;
* a failed probe cycle still marks the monitor alive, so the container healthcheck cannot
  mistake a site outage for a dead monitor;
* a gap between successful beats becomes a displayed outage, with the reason distinguishing
  a monitor restart from probes failing while it ran.
"""

import socket
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import core.monitor


@contextmanager
def _serving(status: int):
    """A local HTTP server answering every path with `status`, for real probes."""
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - BaseHTTPRequestHandler's spelling
            self.send_response(status)
            self.end_headers()

        def log_message(self, *args):  # noqa: D401 - silence test-server noise
            """Keep the test output clean."""

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/healthz"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_targets_are_read_from_the_environment(monkeypatch):
    monkeypatch.setenv(
        "MONITOR_TARGETS",
        "http://127.0.0.1:8080/healthz, https://127.0.0.1:8443/healthz,",
    )

    assert core.monitor.monitored_targets() == (
        "http://127.0.0.1:8080/healthz",
        "https://127.0.0.1:8443/healthz",
    )


def test_an_empty_target_list_falls_back_to_both_published_ports(monkeypatch):
    monkeypatch.setenv("MONITOR_TARGETS", " , ")

    assert core.monitor.monitored_targets() == core.monitor.DEFAULT_TARGETS
    assert any(url.startswith("http://") for url in core.monitor.DEFAULT_TARGETS)
    assert any(url.startswith("https://") for url in core.monitor.DEFAULT_TARGETS)


def test_a_2xx_response_probes_healthy():
    with _serving(200) as url:
        assert core.monitor.probe_url(url) is True


def test_a_non_2xx_response_is_unhealthy():
    """503 is what /healthz returns when the API cannot reach the database."""
    with _serving(503) as url:
        assert core.monitor.probe_url(url) is False


def test_an_unreachable_port_is_unhealthy():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    # The socket is closed, so nothing is listening on that port any more.

    assert core.monitor.probe_url(f"http://127.0.0.1:{port}/healthz") is False


def test_every_target_must_answer():
    """One healthy port does not hide the other port being down."""
    with _serving(200) as healthy, _serving(503) as unhealthy:
        assert core.monitor.targets_reachable((healthy, healthy)) is True
        assert core.monitor.targets_reachable((healthy, unhealthy)) is False


def test_a_successful_check_writes_a_beat_and_liveness(monkeypatch, tmp_path):
    monkeypatch.setenv("LOG_DIR", str(tmp_path))
    monkeypatch.setattr(core.monitor, "targets_reachable", lambda: True)
    moment = datetime(2026, 10, 4, 5, 26, tzinfo=timezone.utc)

    assert core.monitor.check_once(now=moment) is True

    assert core.monitor.heartbeat_path().is_file()
    assert core.monitor.liveness_path().is_file()
    assert core.monitor.downtime_path().is_file() is False


def test_a_failed_check_marks_liveness_without_a_beat(monkeypatch, tmp_path):
    """The healthcheck is about the monitor process, not about the site being up."""
    monkeypatch.setenv("LOG_DIR", str(tmp_path))
    monkeypatch.setattr(core.monitor, "targets_reachable", lambda: False)
    moment = datetime(2026, 10, 4, 5, 26, tzinfo=timezone.utc)

    assert core.monitor.check_once(now=moment) is False

    assert core.monitor.heartbeat_path().exists() is False
    assert core.monitor.liveness_path().is_file()


def test_a_gap_between_successful_probes_records_an_outage(monkeypatch, tmp_path):
    monkeypatch.setenv("LOG_DIR", str(tmp_path))
    start = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(minutes=5)

    core.monitor.beat(now=start)
    core.monitor.beat(now=start + timedelta(minutes=2))

    [outage] = core.monitor.recent_outages()
    assert outage.reason == "site unreachable"
    assert outage.start == start
    assert outage.end == start + timedelta(minutes=2)


def test_the_first_success_after_startup_says_monitoring_restarted(monkeypatch, tmp_path):
    monkeypatch.setenv("LOG_DIR", str(tmp_path))
    start = datetime.now(timezone.utc) - timedelta(minutes=5)

    core.monitor.beat(now=start)
    core.monitor.beat(startup=True, now=start + timedelta(minutes=2))

    [outage] = core.monitor.recent_outages()
    assert outage.reason == "monitoring restarted"


def test_a_gap_shorter_than_the_threshold_is_not_an_outage(monkeypatch, tmp_path):
    monkeypatch.setenv("LOG_DIR", str(tmp_path))
    start = datetime.now(timezone.utc) - timedelta(minutes=5)

    core.monitor.beat(now=start)
    core.monitor.beat(now=start + timedelta(seconds=45))

    assert core.monitor.recent_outages() == []


def test_an_outage_that_started_before_the_window_is_still_included(monkeypatch, tmp_path):
    """The report is an overlap query, not "incidents that started in the window".

    A seven-day report must still show the tail of an outage that began eight days ago and
    ended six days ago; cutting it off at the start would turn real downtime into green.
    """
    monkeypatch.setenv("LOG_DIR", str(tmp_path))
    now = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)
    core.monitor.record_outage(
        now - timedelta(days=8),
        now - timedelta(days=6),
        "straddles-the-window",
    )

    [outage] = core.monitor.recent_outages(days=7, now=now)

    assert outage.reason == "straddles-the-window"
    assert outage.end > now - timedelta(days=7)


def test_an_outage_ending_at_the_window_start_is_not_in_the_window(monkeypatch, tmp_path):
    """Intervals are half-open: a one-minute outage at the boundary has no overlap."""
    monkeypatch.setenv("LOG_DIR", str(tmp_path))
    now = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)
    window_start = now - timedelta(days=7)
    core.monitor.record_outage(
        window_start - timedelta(minutes=1),
        window_start,
        "ends-on-the-boundary",
    )

    assert core.monitor.recent_outages(days=7, now=now) == []
