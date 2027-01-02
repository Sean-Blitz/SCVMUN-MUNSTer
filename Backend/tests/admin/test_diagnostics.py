"""API tests for the admin diagnostics and export routes (§8.1–§8.2).

These are the routes that answer "is the conference healthy, and what do I take away with
me". Each has a non-obvious contract:

* ``dashboard-stats`` counts delegates per committee and reports storage as GiB; an empty
  ``downtimeEvents`` is meaningful (it renders "No downtime");
* the two log downloads are **always** ``text/plain`` - a JSON error body would be saved into
  the .txt file - and a log that was never written is an empty file, not a 404;
* the CSV export is a full dump (access codes included), requires the admin's password
  again, and records the download in the technical log, because the file is as sensitive
  as the database.
"""

from datetime import datetime, timedelta, timezone

import pytest

import core.audit
import core.monitor
import core.security
from crud.database_schema import WebEvent

DIAGNOSTIC_ROUTES = [
    ("get", "/api/admin/dashboard-stats", {}),
    ("get", "/api/admin/logs/business.txt", {}),
    ("get", "/api/admin/logs/technology.txt", {}),
    ("post", "/api/admin/export/database.csv", {"json": {"password": "irrelevant"}}),
]


# ---------------------------------------------------------------------------
# The gate
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("method,path,kwargs", DIAGNOSTIC_ROUTES)
def test_every_route_refuses_an_anonymous_caller(client, method, path, kwargs):
    response = getattr(client, method)(path, **kwargs)

    assert response.status_code == 401
    assert response.json() == {"message": "Authentication required."}


@pytest.mark.parametrize("method,path,kwargs", DIAGNOSTIC_ROUTES)
def test_every_route_is_admin_only(client, delegate_headers, method, path, kwargs):
    """Server health, audit logs and a database dump are not a delegate's business."""
    response = getattr(client, method)(path, headers=delegate_headers, **kwargs)

    assert response.status_code == 403
    assert response.json() == {
        "message": "You do not have permission to access this resource."
    }


# ---------------------------------------------------------------------------
# GET /admin/dashboard-stats
# ---------------------------------------------------------------------------


def test_the_stats_count_delegates_per_committee(client, factory, admin_headers, committee, school):
    unsc = factory.committee("UNSC")
    factory.new_delegate(committee, school, country="France")
    factory.new_delegate(committee, school, country="Spain")
    factory.new_delegate(unsc, school, country="Italy")

    body = client.get("/api/admin/dashboard-stats", headers=admin_headers).json()

    assert body["totalDelegates"] == 3
    assert body["committeeCounts"] == [
        {"committee": "DISEC", "count": 2, "doubleDelegation": False},
        {"committee": "UNSC", "count": 1, "doubleDelegation": False},
    ]


def test_double_delegation_is_reflected_in_the_stats(
    client, factory, admin_headers, committee, school
):
    ecosoc = factory.committee("ECOSOC", double_delegation=True)
    factory.new_delegate(committee, school, country="France")
    factory.new_delegate(ecosoc, school, country="Spain")

    body = client.get("/api/admin/dashboard-stats", headers=admin_headers).json()

    assert body["totalDelegates"] == 3
    assert body["committeeCounts"] == [
        {"committee": "DISEC", "count": 1, "doubleDelegation": False},
        {"committee": "ECOSOC", "count": 2, "doubleDelegation": True},
    ]


def test_storage_is_reported_in_gib(client, admin_headers):
    """The volume is read from ``STORAGE_PATH``; both numbers are floats in GiB."""
    storage = client.get("/api/admin/dashboard-stats", headers=admin_headers).json()["storage"]

    assert isinstance(storage["usedGb"], float)
    assert isinstance(storage["totalGb"], float)
    assert storage["totalGb"] > 0
    assert 0 <= storage["usedGb"] <= storage["totalGb"]


def test_no_recorded_outage_reads_as_full_uptime(
    client, admin_headers, monkeypatch, tmp_path
):
    """An empty list is the "No downtime" state, including on a fresh install.

    ``LOG_DIR`` is redirected so this really is a fresh install: ``downtime.log`` accumulates
    for the whole session, and other tests legitimately record outages in it.
    """
    monkeypatch.setenv("LOG_DIR", str(tmp_path))

    assert client.get("/api/admin/dashboard-stats", headers=admin_headers).json()[
        "downtimeEvents"
    ] == []


def test_a_recorded_outage_reaches_the_dashboard(client, admin_headers):
    """The monitor infers outages from probe gaps; the dashboard reports the last 30 days.

    The reason is unique to this test because ``downtime.log`` accumulates for the session.
    """
    end = datetime.now(timezone.utc)
    core.monitor.record_outage(end - timedelta(minutes=5), end, "api-test-outage")

    events = [
        event
        for event in client.get(
            "/api/admin/dashboard-stats", headers=admin_headers
        ).json()["downtimeEvents"]
        if event["reason"] == "api-test-outage"
    ]

    assert len(events) == 1
    # Legacy display strings remain for the existing admin timeline, while the raw values
    # let both it and the public page bucket the incident into local days.
    assert {
        "id",
        "startTime",
        "endTime",
        "duration",
        "reason",
        "startIso",
        "endIso",
        "durationSeconds",
    } == set(events[0])
    assert events[0]["durationSeconds"] == 300
    assert events[0]["startIso"].endswith("+00:00")


def test_the_dashboard_reports_outages_older_than_a_week(client, admin_headers):
    """The old seven-day horizon would have hidden a three-week-old incident."""
    now = datetime.now(timezone.utc)
    recent_end = now - timedelta(days=20)
    ancient_end = now - timedelta(days=31)
    core.monitor.record_outage(
        recent_end - timedelta(minutes=5), recent_end, "admin-window-twenty-days"
    )
    core.monitor.record_outage(
        ancient_end - timedelta(minutes=5), ancient_end, "admin-window-thirty-one-days"
    )

    reasons = [
        event["reason"]
        for event in client.get(
            "/api/admin/dashboard-stats", headers=admin_headers
        ).json()["downtimeEvents"]
    ]

    assert "admin-window-twenty-days" in reasons
    assert "admin-window-thirty-one-days" not in reasons


def test_admin_and_public_publish_the_same_incident(client, admin_headers):
    """One is authenticated and one is not, but the underlying records must not diverge."""
    end = datetime.now(timezone.utc)
    core.monitor.record_outage(
        end - timedelta(minutes=5), end, "admin-public-parity-outage"
    )

    admin_event = next(
        event
        for event in client.get(
            "/api/admin/dashboard-stats", headers=admin_headers
        ).json()["downtimeEvents"]
        if event["reason"] == "admin-public-parity-outage"
    )
    public_event = next(
        event
        for event in client.get("/api/status/downtime").json()["events"]
        if event["reason"] == "admin-public-parity-outage"
    )

    for key in ("id", "startIso", "endIso", "durationSeconds", "reason"):
        assert admin_event[key] == public_event[key]


# ---------------------------------------------------------------------------
# GET /admin/logs/*
# ---------------------------------------------------------------------------


def test_the_business_log_downloads_as_plain_text(client, admin_headers):
    core.audit.business("grade.saved", actor="chair:1", total="18/20")

    response = client.get("/api/admin/logs/business.txt", headers=admin_headers)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert "grade.saved" in response.text
    assert "business.log" in response.headers["content-disposition"]


def test_the_technology_log_downloads_as_plain_text(client, admin_headers):
    """The route is ``technology.txt`` but the file is ``technical.log`` - two names, one log."""
    core.audit.technical("login.ok", actor="delegate:1")

    response = client.get("/api/admin/logs/technology.txt", headers=admin_headers)

    assert response.status_code == 200
    assert response.text

    response = client.get("/api/admin/logs/technology.txt", headers=admin_headers)
    assert "technology.log" in response.headers["content-disposition"]


def test_a_log_that_was_never_written_is_an_empty_file(
    client, admin_headers, monkeypatch, tmp_path
):
    """200 with no bytes, not a 404: the frontend saves whatever arrives.

    A JSON error body here would be written into the downloaded .txt file.

    ``LOG_DIR`` is redirected rather than the real file deleted. The audit handler keeps an
    open descriptor, so unlinking the log would send every later line to an unlinked inode -
    the file would never reappear and every audit assertion in the session would fail.
    """
    monkeypatch.setenv("LOG_DIR", str(tmp_path))

    response = client.get("/api/admin/logs/business.txt", headers=admin_headers)

    assert response.status_code == 200
    assert response.text == ""


# ---------------------------------------------------------------------------
# POST /admin/export/database.csv
# ---------------------------------------------------------------------------


ADMIN_PASSWORD = "Admin!2026"


@pytest.fixture()
def export_password(admin, db):
    """Give the admin a password so the export's re-authentication can succeed."""
    admin.password_hash = core.security.hash_password(ADMIN_PASSWORD)
    db.commit()
    return ADMIN_PASSWORD


def test_the_export_requires_the_admin_password(client, admin_headers):
    """An unregistered admin has no password to confirm, so the export stays closed."""
    response = client.post(
        "/api/admin/export/database.csv", json={}, headers=admin_headers
    )

    assert response.status_code == 403
    assert response.json() == {"message": "Incorrect password. Access denied."}


def test_the_export_rejects_a_wrong_password(client, admin_headers, export_password):
    """The file contains credential material, so a wrong password must not release it."""
    before = core.audit.read("technical")

    response = client.post(
        "/api/admin/export/database.csv",
        json={"password": "wrong-password"},
        headers=admin_headers,
    )

    assert response.status_code == 403
    assert response.json() == {"message": "Incorrect password. Access denied."}
    assert "db.exported" not in core.audit.read("technical")[len(before):]


def test_the_export_is_a_csv_with_one_block_per_table(
    client, admin, admin_headers, export_password
):
    """``# <table>`` markers, a header row, then the rows, with a blank line between tables."""
    response = client.post(
        "/api/admin/export/database.csv",
        json={"password": export_password},
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert 'filename="scvmun-export-' in response.headers["content-disposition"]
    assert response.headers["cache-control"] == "no-store"

    body = response.text
    # The UTF-8 BOM is what makes Excel open the file as UTF-8.
    assert body.startswith("\ufeff")
    assert "# accounts" in body
    assert "# delegates" in body
    # A full dump is deliberately unmasked, so the admin's own code is in there.
    assert admin.identifier in body


def test_the_export_is_audited(client, admin_headers, export_password):
    """The file is as sensitive as the database, so taking it is a recorded event."""
    before = core.audit.read("technical")

    client.post(
        "/api/admin/export/database.csv",
        json={"password": export_password},
        headers=admin_headers,
    )

    written = core.audit.read("technical")[len(before):]
    assert "db.exported" in written
    assert "tables=" in written


def test_the_export_is_not_a_get(client, admin_headers):
    """A browser tab or an image tag must not be able to pull the dump by URL alone."""
    response = client.get("/api/admin/export/database.csv", headers=admin_headers)

    assert response.status_code == 405


# ---------------------------------------------------------------------------
# Traffic & logins
# ---------------------------------------------------------------------------


def _beacon(client, visitor_id="visitor-1", path="/delegate/dashboard", **kwargs):
    return client.post(
        "/api/telemetry/visit",
        json={"visitorId": visitor_id, "path": path},
        **kwargs,
    )


def test_traffic_starts_empty_on_a_fresh_install(client, admin_headers):
    traffic = client.get("/api/admin/dashboard-stats", headers=admin_headers).json()[
        "traffic"
    ]

    assert traffic["timeZone"] == "UTC"
    assert traffic["totalVisits"] == 0
    assert traffic["totalLogins"] == 0
    assert traffic["visitsToday"] == 0
    assert traffic["uniqueVisitorsToday"] == 0
    assert traffic["loginsToday"] == 0
    assert len(traffic["daily"]) == 14
    assert all(day["visits"] == 0 and day["logins"] == 0 for day in traffic["daily"])


def test_the_beacon_counts_page_views_and_distinct_visitors(client, admin_headers):
    assert _beacon(client, "visitor-1", "/delegate/dashboard").status_code == 204
    assert _beacon(client, "visitor-1", "/delegate/waivers").status_code == 204
    assert _beacon(client, "visitor-2", "/program").status_code == 204

    traffic = client.get("/api/admin/dashboard-stats", headers=admin_headers).json()[
        "traffic"
    ]

    assert traffic["totalVisits"] == 3
    assert traffic["visitsToday"] == 3
    assert traffic["uniqueVisitorsToday"] == 2


def test_the_beacon_ignores_admin_pages_bots_and_bad_paths(client, admin_headers):
    assert _beacon(client, path="/admin/dashboard").status_code == 204
    assert _beacon(
        client, path="/delegate/dashboard", headers={"User-Agent": "Googlebot/2.1"}
    ).status_code == 204
    assert _beacon(client, path="not-a-route").status_code == 204

    traffic = client.get("/api/admin/dashboard-stats", headers=admin_headers).json()[
        "traffic"
    ]

    assert traffic["totalVisits"] == 0


def test_the_beacon_validates_the_payload_shape(client):
    response = client.post(
        "/api/telemetry/visit",
        json={"visitorId": "x" * 101, "path": "/delegate/dashboard"},
    )

    assert response.status_code == 422


def test_the_beacon_does_not_accept_an_admin_route_but_still_returns_204(client):
    """The filter is silent by design; a blocked row is not an error the page sees."""
    response = _beacon(client, path="/admin/dashboard")

    assert response.status_code == 204
    assert response.content == b""


def test_login_is_counted_but_registration_is_not(client, factory, admin_headers):
    factory.account(role="delegate", identifier="TRAFFIC-LOGIN-1", password_hash=None)

    registered = client.post(
        "/api/auth/register",
        json={"hash": "TRAFFIC-LOGIN-1", "password": "Str0ng!pass"},
    )
    assert registered.status_code == 200
    traffic = client.get("/api/admin/dashboard-stats", headers=admin_headers).json()[
        "traffic"
    ]
    assert traffic["totalLogins"] == 0

    logged_in = client.post(
        "/api/auth/login",
        json={"hash": "TRAFFIC-LOGIN-1", "password": "Str0ng!pass"},
    )
    assert logged_in.status_code == 200
    traffic = client.get("/api/admin/dashboard-stats", headers=admin_headers).json()[
        "traffic"
    ]
    assert traffic["totalLogins"] == 1
    assert traffic["loginsToday"] == 1


def test_daily_counts_are_grouped_in_the_requested_time_zone(client, db, admin_headers):
    """03:00 UTC is still the previous calendar day in Los Angeles."""
    event_day = (datetime.now(timezone.utc) - timedelta(days=3)).date()
    db.add(
        WebEvent(
            kind="visit",
            occurred_at=datetime(event_day.year, event_day.month, event_day.day, 3, 0),
            visitor_hash="a" * 64,
            path="/program",
        )
    )
    db.commit()

    utc_traffic = client.get(
        "/api/admin/dashboard-stats", headers=admin_headers
    ).json()["traffic"]
    pacific_traffic = client.get(
        "/api/admin/dashboard-stats?tz=America/Los_Angeles", headers=admin_headers
    ).json()["traffic"]

    utc_days = {day["date"]: day for day in utc_traffic["daily"]}
    pacific_days = {day["date"]: day for day in pacific_traffic["daily"]}
    assert utc_days[event_day.isoformat()]["visits"] == 1
    assert pacific_days[(event_day - timedelta(days=1)).isoformat()]["visits"] == 1
    assert pacific_traffic["timeZone"] == "America/Los_Angeles"


def test_an_unknown_time_zone_is_a_400(client, admin_headers):
    response = client.get(
        "/api/admin/dashboard-stats?tz=Not/AZone", headers=admin_headers
    )

    assert response.status_code == 400
    assert response.json() == {"message": "Unknown time zone."}
