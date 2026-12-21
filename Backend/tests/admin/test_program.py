"""API tests for the Event Program page and its admin editor.

Run with:

    cd Backend && .venv/bin/python -m pytest tests/admin/test_program.py -v
"""

import core.program_images
from crud.database_schema import ProgramContent, ProgramImage


# Enough of a PNG for the magic-byte sniff; the endpoint does not decode the pixels.
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _admin_document(client, admin_headers):
    response = client.get("/api/admin/program", headers=admin_headers)
    assert response.status_code == 200
    return response.json()


def _upload(client, admin_headers, name="room-map.png", data=PNG_BYTES, kind="image/png"):
    return client.post(
        "/api/admin/program/images",
        files={"image": (name, data, kind)},
        headers=admin_headers,
    )


def test_public_program_returns_the_default_document(client):
    response = client.get("/api/program")

    assert response.status_code == 200
    body = response.json()
    assert body["released"] is True
    assert body["conferenceName"] == "SCVMUN Munster"
    assert body["letter"]["title"] == "Letter from the Secretary General"
    assert body["letter"]["topImage"] is None
    assert len(body["schedule"]) == 2
    assert body["committeeMap"]["committees"][0]["image"] is None
    assert body["committeeMap"]["committees"][0]["pingUrl"] == ""
    assert body["restaurants"]["items"][0]["name"] == "Restaurant Name"


def test_admin_read_fills_missing_keys_from_an_older_saved_document(
    client, admin_headers, db
):
    db.add(
        ProgramContent(
            id=1,
            content={
                "restaurants": {
                    "title": "Old Restaurants",
                    "image": None,
                    "placeholder": "Old placeholder",
                    "caption": "Old caption",
                }
            },
        )
    )
    db.commit()

    response = client.get("/api/admin/program", headers=admin_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["restaurants"]["title"] == "Old Restaurants"
    assert body["restaurants"]["items"][0]["name"] == "Restaurant Name"
    assert body["letter"]["title"] == "Letter from the Secretary General"


def test_admin_routes_require_the_admin_role(client, delegate_headers):
    assert client.get("/api/admin/program").status_code == 401
    assert client.get("/api/program").status_code == 200

    response = client.get("/api/admin/program", headers=delegate_headers)
    assert response.status_code == 403
    assert response.json() == {
        "message": "You do not have permission to access this resource."
    }


def test_release_toggle_requires_the_admin_role(client, delegate_headers):
    response = client.patch(
        "/api/admin/program/release", json={"released": False}
    )
    assert response.status_code == 401

    response = client.patch(
        "/api/admin/program/release",
        json={"released": False},
        headers=delegate_headers,
    )
    assert response.status_code == 403


def test_release_toggle_hides_and_restores_the_public_document(
    client, admin_headers, db
):
    draft = _admin_document(client, admin_headers)
    draft["conferenceName"] = "Hidden until release"
    assert client.put("/api/admin/program", json=draft, headers=admin_headers).status_code == 200

    hidden = client.patch(
        "/api/admin/program/release",
        json={"released": False},
        headers=admin_headers,
    )
    assert hidden.status_code == 200
    assert hidden.json() == {"released": False}

    public = client.get("/api/program")
    assert public.status_code == 200
    assert public.json() == {
        "released": False,
        "message": "Program not released yet",
    }

    admin = client.get("/api/admin/program", headers=admin_headers)
    assert admin.status_code == 200
    assert admin.json()["released"] is False
    assert admin.json()["conferenceName"] == "Hidden until release"

    restored = client.patch(
        "/api/admin/program/release",
        json={"released": True},
        headers=admin_headers,
    )
    assert restored.status_code == 200
    assert restored.json() == {"released": True}
    assert client.get("/api/program").json()["conferenceName"] == "Hidden until release"


def test_release_toggle_without_a_saved_row_creates_the_default_row(
    client, admin_headers, db
):
    assert db.get(ProgramContent, 1) is None

    response = client.patch(
        "/api/admin/program/release",
        json={"released": False},
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert client.get("/api/program").json()["message"] == "Program not released yet"

    db.expire_all()
    row = db.get(ProgramContent, 1)
    assert row is not None
    assert row.released is False
    assert row.content["conferenceName"] == "SCVMUN Munster"


def test_admin_can_save_text_lists_and_the_public_read_sees_it(
    client, admin_headers, db
):
    draft = _admin_document(client, admin_headers)
    draft["conferenceName"] = "SCVMUN Munster 2027"
    draft["letter"]["body"] = "Welcome to the conference."
    draft["specialThanks"]["members"].append(
        {"name": "New School", "role": "Participating School"}
    )
    draft["directors"]["members"][0]["name"] = "Alex Director"
    draft["schedule"].append(
        {
            "title": "Day 3",
            "date": "TBD",
            "topImage": None,
            "bottomImage": None,
            "items": [
                {"time": "10:00", "title": "Extra session", "location": "Room 1"}
            ],
        }
    )
    draft["committeeMap"]["title"] = "Committee Rooms"
    draft["committeeMap"]["committees"].append(
        {
            "name": "New Committee",
            "image": None,
            "pingUrl": "https://maps.google.com/?cid=456",
        }
    )
    draft["restaurants"]["items"] = [
        {
            "name": "The Corner Café",
            "description": "A good place to eat.",
            "pingUrl": "https://maps.google.com/?cid=123",
        }
    ]

    response = client.put("/api/admin/program", json=draft, headers=admin_headers)

    assert response.status_code == 200
    saved = response.json()
    assert saved["conferenceName"] == "SCVMUN Munster 2027"
    assert saved["specialThanks"]["members"][-1]["name"] == "New School"
    assert saved["directors"]["members"][0]["name"] == "Alex Director"
    assert saved["schedule"][-1]["items"][0]["title"] == "Extra session"
    assert saved["committeeMap"]["committees"][-1]["name"] == "New Committee"
    assert saved["committeeMap"]["committees"][-1]["pingUrl"] == (
        "https://maps.google.com/?cid=456"
    )
    assert saved["restaurants"]["items"][0]["name"] == "The Corner Café"

    public = client.get("/api/program")
    assert public.status_code == 200
    assert public.json() == saved

    row = db.get(ProgramContent, 1)
    assert row is not None
    assert row.content["conferenceName"] == "SCVMUN Munster 2027"
    assert row.content["committeeMap"]["committees"][-1] == {
        "name": "New Committee",
        "image": None,
        "pingUrl": "https://maps.google.com/?cid=456",
    }


def test_saving_an_invalid_restaurant_ping_url_is_rejected(client, admin_headers):
    draft = _admin_document(client, admin_headers)
    draft["restaurants"]["items"] = [
        {
            "name": "Bad Link",
            "description": "This link should not be saved.",
            "pingUrl": "javascript:alert(1)",
        }
    ]

    response = client.put("/api/admin/program", json=draft, headers=admin_headers)

    assert response.status_code == 400
    assert "full http(s) address" in response.json()["message"]


def test_saving_an_invalid_committee_ping_url_is_rejected(client, admin_headers):
    draft = _admin_document(client, admin_headers)
    draft["committeeMap"]["committees"][0]["pingUrl"] = "javascript:alert(1)"

    response = client.put("/api/admin/program", json=draft, headers=admin_headers)

    assert response.status_code == 400
    assert "full http(s) address" in response.json()["message"]


def test_uploaded_image_is_served_and_stored_on_disk(
    client, admin_headers, db, program_images_dir
):
    response = _upload(client, admin_headers)

    assert response.status_code == 201
    image = response.json()
    assert image == {
        "id": image["id"],
        "url": f"/api/program/images/{image['id']}",
        "alt": "",
    }

    row = db.get(ProgramImage, image["id"])
    assert row is not None
    stored = program_images_dir / row.file_name
    assert stored.is_file()
    assert row.file_name != "room-map.png"
    assert row.original_name == "room-map.png"

    served = client.get(image["url"])
    assert served.status_code == 200
    assert served.content == PNG_BYTES
    assert served.headers["content-type"].startswith("image/png")


def test_upload_rejects_non_images(client, admin_headers):
    response = _upload(
        client,
        admin_headers,
        name="not-an-image.svg",
        data=b"<svg xmlns='http://www.w3.org/2000/svg'></svg>",
        kind="image/svg+xml",
    )

    assert response.status_code == 400
    assert "JPG, PNG, WebP or GIF" in response.json()["message"]


def test_upload_rejects_an_oversized_image(client, admin_headers, monkeypatch):
    monkeypatch.setattr(core.program_images, "MAX_PROGRAM_IMAGE_BYTES", 10)

    response = _upload(client, admin_headers)

    assert response.status_code == 413
    assert response.json()["message"] == "The image is larger than 0 MB."


def test_saving_the_document_attaches_image_urls_and_stores_only_the_reference(
    client, admin_headers, db
):
    image = _upload(client, admin_headers).json()
    draft = _admin_document(client, admin_headers)
    draft["letter"]["topImage"] = {"id": image["id"], "alt": "Secretary General"}

    response = client.put("/api/admin/program", json=draft, headers=admin_headers)

    assert response.status_code == 200
    resolved = response.json()["letter"]["topImage"]
    assert resolved == {
        "id": image["id"],
        "url": image["url"],
        "alt": "Secretary General",
    }
    assert client.get("/api/program").json()["letter"]["topImage"] == resolved

    row = db.get(ProgramContent, 1)
    assert row.content["letter"]["topImage"] == {
        "id": image["id"],
        "alt": "Secretary General",
    }


def test_saving_a_document_with_an_unknown_image_is_rejected(client, admin_headers):
    draft = _admin_document(client, admin_headers)
    draft["letter"]["topImage"] = {"id": 999999, "alt": ""}

    response = client.put("/api/admin/program", json=draft, headers=admin_headers)

    assert response.status_code == 400
    assert "999999" in response.json()["message"]
    assert _admin_document(client, admin_headers)["letter"]["topImage"] is None


def test_delete_endpoint_deletes_an_unreferenced_upload(
    client, admin_headers, db, program_images_dir
):
    image = _upload(client, admin_headers).json()
    row = db.get(ProgramImage, image["id"])
    stored = program_images_dir / row.file_name
    assert stored.is_file()

    response = client.delete(
        f"/api/admin/program/images/{image['id']}", headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json() == {"deleted": True}
    db.expire_all()
    assert db.get(ProgramImage, image["id"]) is None
    assert not stored.exists()
    assert client.get(image["url"]).status_code == 404


def test_delete_endpoint_refuses_an_image_the_saved_document_uses(
    client, admin_headers, db
):
    image = _upload(client, admin_headers).json()
    draft = _admin_document(client, admin_headers)
    draft["letter"]["topImage"] = {"id": image["id"], "alt": ""}
    saved = client.put("/api/admin/program", json=draft, headers=admin_headers)
    assert saved.status_code == 200

    response = client.delete(
        f"/api/admin/program/images/{image['id']}", headers=admin_headers
    )

    assert response.status_code == 409
    assert "still used by the saved program" in response.json()["message"]
    assert db.get(ProgramImage, image["id"]) is not None


def test_removing_an_image_from_the_document_deletes_it_on_save(
    client, admin_headers, db, program_images_dir
):
    image = _upload(client, admin_headers).json()
    draft = _admin_document(client, admin_headers)
    draft["letter"]["topImage"] = {"id": image["id"], "alt": ""}
    assert client.put("/api/admin/program", json=draft, headers=admin_headers).status_code == 200

    row = db.get(ProgramImage, image["id"])
    stored = program_images_dir / row.file_name
    assert stored.is_file()

    draft = _admin_document(client, admin_headers)
    draft["letter"]["topImage"] = None
    response = client.put("/api/admin/program", json=draft, headers=admin_headers)

    assert response.status_code == 200
    assert response.json()["letter"]["topImage"] is None
    db.expire_all()
    assert db.get(ProgramImage, image["id"]) is None
    assert not stored.exists()
    assert client.get(image["url"]).status_code == 404
