"""API tests for full-screen announcements and their per-account acknowledgement state."""

import core.announcement_images

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
CREATE = "/api/admin/announcements"
CURRENT = "/api/announcements/current"


def _create(client, headers, *, roles=("delegate",), body="Read this.", **extra):
    return client.post(
        CREATE,
        json={"roles": list(roles), "bodyMarkdown": body, **extra},
        headers=headers,
    )


def _url(announcement_id):
    return f"/api/announcements/{announcement_id}"


def _admin_url(announcement_id):
    return f"/api/admin/announcements/{announcement_id}"


def test_announcement_routes_require_the_right_role(client, delegate_headers, admin_headers):
    assert client.get(CURRENT).status_code == 401
    assert client.post(CREATE, json={"roles": ["delegate"], "bodyMarkdown": "x"}).status_code == 401
    assert client.post(
        CREATE,
        json={"roles": ["delegate"], "bodyMarkdown": "x"},
        headers=delegate_headers,
    ).status_code == 403

    created = _create(client, admin_headers)
    assert created.status_code == 201
    assert client.post(
        f"{_url(created.json()['id'])}/acknowledge",
        json={"revision": 1},
        headers=admin_headers,
    ).status_code == 403


def test_role_map_is_isolated_and_admin_sees_every_role(client, admin_headers, factory):
    delegate = factory.account(role="delegate", name="Delegate")
    advisor = factory.account(role="advisor", name="Advisor")
    chair = factory.account(role="chair", name="Chair")
    delegate_headers = factory.headers(delegate)
    advisor_headers = factory.headers(advisor)
    chair_headers = factory.headers(chair)

    created = _create(client, admin_headers, roles=["delegate", "chair"], body="Opening at 09:00.")
    assert created.status_code == 201

    delegate_view = client.get(CURRENT, headers=delegate_headers).json()
    assert list(delegate_view["messages"]) == ["delegate"]
    assert delegate_view["messages"]["delegate"]["acknowledged"] is False
    assert client.get(CURRENT, headers=advisor_headers).json()["messages"]["advisor"] is None
    assert client.get(CURRENT, headers=chair_headers).json()["messages"]["chair"]["id"] == created.json()["id"]

    admin_view = client.get(CURRENT, headers=admin_headers).json()
    assert set(admin_view["messages"]) == {"delegate", "advisor", "chair"}
    assert admin_view["messages"]["delegate"]["roles"] == ["delegate", "chair"]
    assert len(admin_view["announcements"]) == 1


def test_only_one_live_announcement_per_role_and_audience_changes_preserve_revision(
    client, admin_headers, factory
):
    first = _create(client, admin_headers, roles=["delegate"], body="First.")
    assert first.status_code == 201
    first_id = first.json()["id"]

    conflict = _create(client, admin_headers, roles=["delegate"], body="Second.")
    assert conflict.status_code == 409

    advisor = factory.account(role="advisor", name="Advisor")
    delegate = factory.account(role="delegate", name="Delegate")
    delegate_headers = factory.headers(delegate)
    ack = client.post(
        f"{_url(first_id)}/acknowledge",
        json={"revision": 1},
        headers=delegate_headers,
    )
    assert ack.status_code == 204

    patched = client.patch(
        _admin_url(first_id),
        json={"expectedRevision": 1, "roles": ["delegate", "advisor"]},
        headers=admin_headers,
    )
    assert patched.status_code == 200
    assert patched.json()["revision"] == 1
    assert patched.json()["roles"] == ["delegate", "advisor"]
    assert client.get(CURRENT, headers=delegate_headers).json()["messages"]["delegate"]["acknowledged"] is True
    advisor_headers = factory.headers(advisor)
    assert client.get(CURRENT, headers=advisor_headers).json()["messages"]["advisor"]["acknowledged"] is False

    # Removing a role clears its ack, so a later re-add prompts again.
    client.patch(
        _admin_url(first_id),
        json={"expectedRevision": 1, "roles": ["advisor"]},
        headers=admin_headers,
    )
    client.patch(
        _admin_url(first_id),
        json={"expectedRevision": 1, "roles": ["delegate", "advisor"]},
        headers=admin_headers,
    )
    assert client.get(CURRENT, headers=delegate_headers).json()["messages"]["delegate"]["acknowledged"] is False


def test_revision_edit_reopens_for_the_same_account_across_logins(
    client, admin_headers, factory
):
    delegate = factory.account(role="delegate", name="Delegate")
    first_login = factory.headers(delegate)
    created = _create(client, admin_headers).json()
    ann_id = created["id"]
    assert client.post(
        f"{_url(ann_id)}/acknowledge", json={"revision": 1}, headers=first_login
    ).status_code == 204

    # A fresh token for the same account must not reset the acknowledgement.
    second_login = factory.headers(delegate)
    assert client.get(CURRENT, headers=second_login).json()["messages"]["delegate"]["acknowledged"] is True

    stale = client.patch(
        _admin_url(ann_id),
        json={"expectedRevision": 2, "bodyMarkdown": "No."},
        headers=admin_headers,
    )
    assert stale.status_code == 409

    edited = client.patch(
        _admin_url(ann_id),
        json={"expectedRevision": 1, "bodyMarkdown": "Changed."},
        headers=admin_headers,
    )
    assert edited.status_code == 200
    assert edited.json()["revision"] == 2
    assert client.get(CURRENT, headers=second_login).json()["messages"]["delegate"]["acknowledged"] is False
    assert client.post(
        f"{_url(ann_id)}/acknowledge", json={"revision": 1}, headers=second_login
    ).status_code == 409


def test_image_upload_attach_access_and_removal(client, admin_headers, factory, db):
    delegate = factory.account(role="delegate", name="Delegate")
    advisor = factory.account(role="advisor", name="Advisor")
    delegate_headers = factory.headers(delegate)
    advisor_headers = factory.headers(advisor)

    uploaded = client.post(
        "/api/admin/announcements/images",
        files={"image": ("map.png", PNG_BYTES, "image/png")},
        headers=admin_headers,
    )
    assert uploaded.status_code == 201
    image_id = uploaded.json()["id"]

    created = _create(client, admin_headers, imageId=image_id, imageAlt="A map of the hall.")
    assert created.status_code == 201
    ann_id = created.json()["id"]
    assert created.json()["image"] == {"id": image_id, "alt": "A map of the hall."}

    assert client.get(f"{_url(ann_id)}/image", headers=delegate_headers).status_code == 200
    assert client.get(f"{_url(ann_id)}/image", headers=advisor_headers).status_code == 404
    assert client.get(f"{_url(ann_id)}/image").status_code == 401
    assert client.get(f"{_url(ann_id)}/image", headers=admin_headers).status_code == 200

    bad = client.post(
        "/api/admin/announcements/images",
        files={"image": ("bad.svg", b"<svg></svg>", "image/svg+xml")},
        headers=admin_headers,
    )
    assert bad.status_code == 400

    removed = client.patch(
        _admin_url(ann_id),
        json={"expectedRevision": 1, "imageId": None},
        headers=admin_headers,
    )
    assert removed.status_code == 200
    assert removed.json()["image"] is None
    assert removed.json()["revision"] == 2
    assert client.get(f"{_url(ann_id)}/image", headers=delegate_headers).status_code == 404


def test_delete_withdraws_and_frees_the_role(client, admin_headers, delegate_headers):
    created = _create(client, admin_headers).json()
    ann_id = created["id"]
    assert client.delete(_admin_url(ann_id), headers=admin_headers).status_code == 204
    assert client.get(CURRENT, headers=delegate_headers).json()["messages"]["delegate"] is None
    assert _create(client, admin_headers).status_code == 201


def test_replacing_and_deleting_an_image_cleans_the_old_file(
    client, admin_headers, factory
):
    def upload():
        response = client.post(
            "/api/admin/announcements/images",
            files={"image": ("map.png", PNG_BYTES, "image/png")},
            headers=admin_headers,
        )
        assert response.status_code == 201
        return response.json()["id"]

    first, second = upload(), upload()
    created = _create(client, admin_headers, imageId=first, imageAlt="Old map.")
    assert created.status_code == 201
    ann_id = created.json()["id"]
    # The second upload is still a staged, unlinked image.
    assert len(list(core.announcement_images.image_dir().iterdir())) == 2

    replaced = client.patch(
        _admin_url(ann_id),
        json={"expectedRevision": 1, "imageId": second, "imageAlt": "New map."},
        headers=admin_headers,
    )
    assert replaced.status_code == 200
    assert replaced.json()["image"]["id"] == second
    assert len(list(core.announcement_images.image_dir().iterdir())) == 1

    assert client.delete(_admin_url(ann_id), headers=admin_headers).status_code == 204
    assert list(core.announcement_images.image_dir().iterdir()) == []
