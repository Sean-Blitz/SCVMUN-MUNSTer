"""API tests for the buttons at the top of the login screen.

Run with:

    cd Backend && .venv/bin/python -m pytest tests/admin/test_login_links.py -v
"""

import pytest

from crud.database_schema import LoginLink


def test_the_public_read_lists_buttons_in_position_order(client, db):
    db.add_all(
        [
            LoginLink(label="Program", url="/program", position=1),
            LoginLink(label="Main Website", url="https://scvmun.com", position=0),
        ]
    )
    db.commit()

    response = client.get("/api/conference/links")

    assert response.status_code == 200
    assert response.json() == {
        "links": [
            {"id": 2, "label": "Main Website", "url": "https://scvmun.com", "position": 0},
            {"id": 1, "label": "Program", "url": "/program", "position": 1},
        ]
    }


def test_admin_can_change_a_destination(client, db, admin_headers):
    link = LoginLink(label="Main Website", url="https://old.example", position=0)
    db.add(link)
    db.commit()

    response = client.patch(
        f"/api/admin/login-links/{link.id}",
        json={"url": "/program"},
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json()["url"] == "/program"
    assert response.json()["label"] == "Main Website"


@pytest.mark.parametrize(
    "url", ["javascript:alert(1)", "//evil.example", "https://example.test\\@evil"]
)
def test_admin_rejects_an_unsafe_destination(client, db, admin_headers, url):
    link = LoginLink(label="Main Website", url="https://scvmun.com", position=0)
    db.add(link)
    db.commit()

    response = client.patch(
        f"/api/admin/login-links/{link.id}",
        json={"url": url},
        headers=admin_headers,
    )

    assert response.status_code == 400


def test_editing_requires_an_admin(client, db, delegate_headers):
    link = LoginLink(label="Main Website", url="https://scvmun.com", position=0)
    db.add(link)
    db.commit()

    response = client.patch(
        f"/api/admin/login-links/{link.id}",
        json={"url": "https://example.test"},
        headers=delegate_headers,
    )

    assert response.status_code == 403


def test_admin_can_add_a_button_at_the_end(client, db, admin_headers):
    db.add(LoginLink(label="Main Website", url="https://scvmun.com", position=0))
    db.commit()

    response = client.post(
        "/api/admin/login-links",
        json={"label": "Program", "url": "/program"},
        headers=admin_headers,
    )

    assert response.status_code == 201
    created = response.json()
    assert created["label"] == "Program"
    assert created["position"] == 1
    assert db.get(LoginLink, created["id"]) is not None


def test_creating_a_button_is_validated_and_admin_only(
    client, db, admin_headers, delegate_headers
):
    bad_url = client.post(
        "/api/admin/login-links",
        json={"label": "Bad", "url": "javascript:alert(1)"},
        headers=admin_headers,
    )
    empty_label = client.post(
        "/api/admin/login-links",
        json={"label": "  ", "url": "/program"},
        headers=admin_headers,
    )
    not_admin = client.post(
        "/api/admin/login-links",
        json={"label": "Program", "url": "/program"},
        headers=delegate_headers,
    )

    assert bad_url.status_code == 400
    assert empty_label.status_code == 400
    assert not_admin.status_code == 403
