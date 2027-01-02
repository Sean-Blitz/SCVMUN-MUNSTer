"""API tests for the public Site Status downtime endpoint.

The route is for the login screen, so its most important properties are that it works
without a token and that it does not accidentally publish the admin diagnostics payload.
"""

from datetime import datetime, timedelta, timezone

import core.monitor

PUBLIC_EVENT_KEYS = {
    "id",
    "startIso",
    "endIso",
    "durationSeconds",
    "reason",
}


def test_public_downtime_is_available_without_a_token(
    client, monkeypatch, tmp_path
):
    """A fresh install returns an empty 30-day report, not an error or a login redirect."""
    monkeypatch.setenv("LOG_DIR", str(tmp_path))

    response = client.get("/api/status/downtime", params={"tz": "UTC"})

    assert response.status_code == 200
    assert response.json()["windowDays"] == 30
    assert response.json()["events"] == []


def test_public_response_contains_only_availability_data(
    client, monkeypatch, tmp_path
):
    """The admin diagnostics endpoint also has delegates, storage and traffic; this must not."""
    monkeypatch.setenv("LOG_DIR", str(tmp_path))

    body = client.get("/api/status/downtime").json()

    assert set(body) == {
        "windowDays",
        "timeZone",
        "windowStart",
        "windowEnd",
        "generatedAt",
        "events",
    }
    for forbidden in ("totalDelegates", "committeeCounts", "storage", "traffic"):
        assert forbidden not in body


def test_public_endpoint_returns_machine_readable_incident_times(
    client, monkeypatch, tmp_path
):
    """The browser needs ISO instants so it can bucket days in the viewer's timezone."""
    monkeypatch.setenv("LOG_DIR", str(tmp_path))
    end = datetime.now(timezone.utc).replace(microsecond=0)
    core.monitor.record_outage(
        end - timedelta(minutes=5), end, "unique-public-machine-readable"
    )

    events = client.get("/api/status/downtime", params={"tz": "UTC"}).json()["events"]
    [event] = [
        entry for entry in events if entry["reason"] == "unique-public-machine-readable"
    ]

    assert set(event) == PUBLIC_EVENT_KEYS
    assert event["durationSeconds"] == 300
    assert event["startIso"].endswith("+00:00")
    assert event["endIso"].endswith("+00:00")


def test_public_endpoint_covers_more_than_the_old_seven_day_window(
    client, monkeypatch, tmp_path
):
    """An outage from three weeks ago must still reach the public report."""
    monkeypatch.setenv("LOG_DIR", str(tmp_path))
    end = datetime.now(timezone.utc) - timedelta(days=20)
    core.monitor.record_outage(
        end - timedelta(minutes=5), end, "unique-public-three-weeks-ago"
    )

    reasons = [
        event["reason"]
        for event in client.get("/api/status/downtime").json()["events"]
    ]

    assert "unique-public-three-weeks-ago" in reasons


def test_an_unknown_time_zone_is_rejected(client):
    response = client.get("/api/status/downtime", params={"tz": "Not/A_Real_Zone"})

    assert response.status_code == 400
    assert response.json() == {"message": "Unknown time zone."}
