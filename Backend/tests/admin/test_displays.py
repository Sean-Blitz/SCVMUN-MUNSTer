"""API tests for GET /admin/displays, the Admin -> Displays tab's single read.

The tab used to issue one request per school for checklist progress plus four other reads,
which exceeded nginx's per-IP burst on a real conference. These tests pin the replacement
contract: one admin-only response with every source the tab needs, with the same ordering
and inclusion rules as the individual reads it replaces.

Run with::

    cd Backend && .venv/bin/python -m pytest tests/admin/test_displays.py -v
"""

from datetime import datetime

import pytest


DISPLAYS_ROUTES = [
    ("get", "/api/admin/displays", {}),
]


# ---------------------------------------------------------------------------
# The gate
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("method,path,kwargs", DISPLAYS_ROUTES)
def test_every_route_refuses_an_anonymous_caller(client, method, path, kwargs):
    response = getattr(client, method)(path, **kwargs)

    assert response.status_code == 401
    assert response.json() == {"message": "Authentication required."}


@pytest.mark.parametrize("method,path,kwargs", DISPLAYS_ROUTES)
def test_every_route_is_admin_only(client, delegate_headers, method, path, kwargs):
    response = getattr(client, method)(path, headers=delegate_headers, **kwargs)

    assert response.status_code == 403
    assert response.json() == {
        "message": "You do not have permission to access this resource."
    }


# ---------------------------------------------------------------------------
# The snapshot
# ---------------------------------------------------------------------------


def test_the_snapshot_is_empty_before_anything_is_configured(client, admin_headers):
    response = client.get("/api/admin/displays", headers=admin_headers)

    assert response.status_code == 200
    assert response.json() == {
        "broadcasts": [],
        "loginLinks": [],
        "committees": [],
        "checklist": {"items": []},
        "schoolChecklists": [],
        "timeline": {"events": []},
    }


def test_the_snapshot_contains_every_displays_source(client, factory, admin_headers):
    """One request must carry broadcasts, committees, labels, every school's ticks and
    the timeline - including rows the editor needs but a delegate never sees."""
    disec = factory.committee("DISEC")
    factory.committee("UNSC")

    alpha = factory.school(
        factory.account(role="advisor", name="Alpha Advisor"), name="Alpha High"
    )
    zeta = factory.school(
        factory.account(role="advisor", name="Zeta Advisor"), name="Zeta High"
    )

    # An expired notice is still the editor's to read and delete.
    factory.broadcast(
        body="Old notice",
        position=0,
        starts_at=datetime(2020, 1, 1),
        ends_at=datetime(2020, 1, 2),
    )
    factory.broadcast(
        kind="link",
        body="Handbook",
        url="https://example.test/handbook",
        committee=disec,
        position=0,
    )

    labels = client.put(
        "/api/admin/checklist",
        json={"items": [{"label": "Submit position papers"}, {"label": "Pay the fee"}]},
        headers=admin_headers,
    ).json()["items"]
    paper_line, fee_line = labels

    # Alpha has ticked the first line, Zeta the second; absent rows must read as unticked.
    client.patch(
        f"/api/admin/schools/{alpha.account_id}/checklist",
        json={"items": [{"id": paper_line["id"], "completed": True}]},
        headers=admin_headers,
    )
    client.patch(
        f"/api/admin/schools/{zeta.account_id}/checklist",
        json={"items": [{"id": fee_line["id"], "completed": True}]},
        headers=admin_headers,
    )

    timeline = client.put(
        "/api/admin/timeline",
        json={
            "events": [
                {
                    "phase": "preConference",
                    "label": "Opening",
                    "starts_at": "2027-01-02T09:00:00",
                },
                {
                    "phase": "preConference",
                    "label": "Check-in",
                    "starts_at": "2027-01-01T09:00:00",
                },
            ]
        },
        headers=admin_headers,
    )
    assert timeline.status_code == 200

    response = client.get("/api/admin/displays", headers=admin_headers)

    assert response.status_code == 200
    body = response.json()

    assert body["committees"] == ["DISEC", "UNSC"]
    assert {row["body"] for row in body["broadcasts"]} == {"Old notice", "Handbook"}
    handbook = next(row for row in body["broadcasts"] if row["body"] == "Handbook")
    assert handbook["committee_name"] == "DISEC"
    assert handbook["url"] == "https://example.test/handbook"

    assert [item["label"] for item in body["checklist"]["items"]] == [
        "Submit position papers",
        "Pay the fee",
    ]

    school_checklists = body["schoolChecklists"]
    assert [entry["school_name"] for entry in school_checklists] == [
        "Alpha High",
        "Zeta High",
    ]
    assert [
        [item["completed"] for item in entry["items"]] for entry in school_checklists
    ] == [[True, False], [False, True]]
    # The advisor hash belongs to Schools Management, not this payload.
    assert all(set(entry) == {"school_id", "school_name", "items"} for entry in school_checklists)

    assert body["timeline"] == timeline.json()
    assert [event["label"] for event in body["timeline"]["events"]] == [
        "Check-in",
        "Opening",
    ]
