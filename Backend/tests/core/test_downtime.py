"""Tests for the availability report shared by the admin and public downtime views."""

from datetime import datetime, timedelta, timezone

import pytest

import core.monitor
from core.domain import downtime, errors


def test_window_is_thirty_local_calendar_days_ending_today():
    """Six PM in California is already the next UTC day, so the local date must drive it."""
    now = datetime(2027, 1, 1, 21, 35, tzinfo=timezone.utc)

    report = downtime.get_report("America/Los_Angeles", now=now)

    assert report.window_days == 30
    assert report.time_zone == "America/Los_Angeles"
    # Jan 1 local minus 29 days is Dec 3; midnight PST is 08:00 UTC.
    assert report.window_start == datetime(2026, 12, 3, 8, 0, tzinfo=timezone.utc)
    assert report.window_end == now


def test_report_keeps_outages_that_overlap_the_local_window(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("LOG_DIR", str(tmp_path))
    now = datetime(2027, 1, 1, 21, 35, tzinfo=timezone.utc)
    empty = downtime.get_report("America/Los_Angeles", now=now)
    window_start = empty.window_start

    core.monitor.record_outage(
        window_start - timedelta(hours=2),
        window_start + timedelta(hours=1),
        "crosses-window-start",
    )
    core.monitor.record_outage(
        window_start - timedelta(hours=3),
        window_start,
        "ends-on-window-start",
    )
    core.monitor.record_outage(
        window_start + timedelta(minutes=1),
        window_start + timedelta(hours=1),
        "inside-window",
    )

    report = downtime.get_report("America/Los_Angeles", now=now)

    assert [outage.reason for outage in report.outages] == [
        "inside-window",
        "crosses-window-start",
    ]
    assert report.outages[1].start < window_start


def test_default_window_is_thirty_days():
    assert downtime.WINDOW_DAYS == 30


def test_an_unknown_time_zone_is_a_domain_error():
    with pytest.raises(errors.UnknownTimeZone):
        downtime.get_report("Not/A_Real_Zone")
