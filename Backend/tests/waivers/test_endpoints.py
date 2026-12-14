"""API tests for the waiver routes (§9): /waivers for signers, /admin/waivers for admins.

What these pin down, beyond the domain unit tests:

* the signer list never carries answers - a browser page load transmits no personal data;
* the role gates: delegates and advisors only on /waivers, admins only on /admin/waivers;
* a form outside your audience is a 404, not a 403;
* `confirmSigned` is enforced over HTTP (409) and the error names the count;
* the admin's signature list is what a validity check reads: school order, advisors first,
  and the typed name;
* deleting a signature lets the person sign again.

Run with::

    cd Backend && .venv/bin/python -m pytest tests/waivers/test_endpoints.py -v
"""

FORM = {
    "title": "Medical & emergency release",
    "description": "Private; used only in an emergency.",
    "agreement": "I confirm the information above is accurate.",
    "audience": "delegate",
    "dueAt": "2026-12-05",
    "questions": [
        {"label": "Emergency contact", "type": "short", "required": True},
        {"label": "Allergies", "type": "long", "required": False},
    ],
}


def _form(client, headers, **overrides):
    response = client.post("/api/admin/waivers", json={**FORM, **overrides}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def _ids(form):
    return {question["label"]: question["id"] for question in form["questions"]}


def _answers(form, **overrides):
    ids = _ids(form)
    answers = {ids["Emergency contact"]: "Dana Rivera", ids["Allergies"]: "peanut"}
    answers.update({ids[label]: value for label, value in overrides.items()})
    return answers


def _sign(client, form_id, headers, *, name="Alex Rivera", answers):
    return client.post(
        f"/api/waivers/{form_id}/sign",
        json={"signatureName": name, "answers": answers},
        headers=headers,
    )


# ----------------------------------------------------------------------- permissions


def test_the_waivers_tab_refuses_an_anonymous_caller(client):
    response = client.get("/api/waivers")

    assert response.status_code == 401
    assert response.json() == {"message": "Authentication required."}


def test_the_waivers_tab_is_for_delegates_and_advisors_only(client, admin_headers):
    response = client.get("/api/waivers", headers=admin_headers)

    assert response.status_code == 403
    assert response.json() == {
        "message": "You do not have permission to access this resource."
    }


def test_the_admin_routes_are_admin_only(client, delegate_headers):
    assert client.get("/api/admin/waivers", headers=delegate_headers).status_code == 403
    assert (
        client.get("/api/admin/waivers/signatures", headers=delegate_headers).status_code == 403
    )


# ----------------------------------------------------------------------- the signer tab


def test_a_delegate_sees_only_their_audience_and_no_answers(
    client, admin_headers, delegate_headers
):
    mine = _form(client, admin_headers)
    _form(client, admin_headers, title="Advisor agreement", audience="advisor")
    _form(client, admin_headers, title="Both roles", audience="both")

    body = client.get("/api/waivers", headers=delegate_headers).json()

    assert [row["title"] for row in body] == [
        "Medical & emergency release",
        "Both roles",
    ]
    assert body[0]["status"] == "pending"
    assert body[0]["dueAt"] == "2026-12-05"
    assert "answers" not in body[0]
    assert mine["id"] == body[0]["id"]


def test_the_agreement_reaches_the_signer(client, admin_headers, delegate_headers):
    form = _form(client, admin_headers)

    view = client.get(f"/api/waivers/{form['id']}", headers=delegate_headers).json()

    assert view["agreement"] == "I confirm the information above is accurate."


def test_a_form_outside_the_audience_is_404(client, admin_headers, delegate_headers):
    advisor_form = _form(client, admin_headers, audience="advisor")

    response = client.get(f"/api/waivers/{advisor_form['id']}", headers=delegate_headers)

    assert response.status_code == 404
    assert response.json() == {"message": "That waiver is not available."}


def test_signing_marks_the_form_signed_and_the_answers_come_back_on_request(
    client, admin_headers, delegate_headers
):
    form = _form(client, admin_headers)

    signed = _sign(client, form["id"], delegate_headers, answers=_answers(form))
    assert signed.status_code == 200, signed.text
    assert signed.json()["resubmitted"] is False

    listed = client.get("/api/waivers", headers=delegate_headers).json()[0]
    assert listed["status"] == "signed" and listed["signedAt"]

    stored = client.get(f"/api/waivers/{form['id']}/signature", headers=delegate_headers)
    assert stored.status_code == 200
    assert stored.json()["signatureName"] == "Alex Rivera"
    assert stored.json()["answers"][_ids(form)["Allergies"]] == "peanut"


def test_a_missing_required_answer_is_400_with_the_label(
    client, admin_headers, delegate_headers
):
    form = _form(client, admin_headers)
    ids = _ids(form)

    response = _sign(client, form["id"], delegate_headers, answers={ids["Allergies"]: "none"})

    assert response.status_code == 400
    assert response.json() == {"message": "Answer required: Emergency contact."}


def test_an_unknown_question_is_400(client, admin_headers, delegate_headers):
    form = _form(client, admin_headers)

    response = _sign(
        client, form["id"], delegate_headers, answers={**_answers(form), "q_nope": "x"}
    )

    assert response.status_code == 400
    assert "q_nope" in response.json()["message"]


def test_resubmitting_reports_resubmitted(client, admin_headers, delegate_headers):
    form = _form(client, admin_headers)
    _sign(client, form["id"], delegate_headers, answers=_answers(form))

    again = _sign(
        client, form["id"], delegate_headers, name="Alex R.",
        answers=_answers(form, Allergies="none"),
    )

    assert again.status_code == 200
    assert again.json()["resubmitted"] is True
    assert again.json()["amendedAt"]

    stored = client.get(f"/api/waivers/{form['id']}/signature", headers=delegate_headers).json()
    assert stored["answers"][_ids(form)["Allergies"]] == "none"
    assert len(stored["amendments"]) == 1


def test_a_bad_payload_is_422_not_400(client, admin_headers):
    """Shapes Pydantic rejects never reach the domain, so the status is 422 by design."""
    empty = client.post(
        "/api/admin/waivers", json={**FORM, "questions": []}, headers=admin_headers
    )
    bad_type = client.post(
        "/api/admin/waivers",
        json={**FORM, "questions": [{"label": "Count", "type": "number"}]},
        headers=admin_headers,
    )

    assert empty.status_code == 422
    assert bad_type.status_code == 422


# ----------------------------------------------------------------------- admin editing


def test_a_structural_edit_is_409_then_200_with_the_signer_count(
    client, admin_headers, delegate_headers
):
    form = _form(client, admin_headers)
    _sign(client, form["id"], delegate_headers, answers=_answers(form))
    edited = {
        **FORM,
        "questions": [
            {"id": _ids(form)["Emergency contact"], "label": "Emergency contact",
             "type": "short", "required": True},
        ],
    }

    blocked = client.put(f"/api/admin/waivers/{form['id']}", json=edited, headers=admin_headers)
    assert blocked.status_code == 409
    assert "1 people have already signed" in blocked.json()["message"]

    accepted = client.put(
        f"/api/admin/waivers/{form['id']}", json={**edited, "confirmSigned": 1},
        headers=admin_headers,
    )
    assert accepted.status_code == 200
    assert accepted.json()["version"] == 2
    assert [version["label"] for version in accepted.json()["versions"]] == ["v1", "v2"]


def test_an_archived_form_disappears_for_the_signer(
    client, admin_headers, delegate_headers
):
    form = _form(client, admin_headers)

    archived = client.patch(
        f"/api/admin/waivers/{form['id']}", json={"active": False}, headers=admin_headers
    )
    assert archived.status_code == 200
    assert archived.json()["active"] is False

    assert client.get("/api/waivers", headers=delegate_headers).json() == []
    assert client.get(f"/api/waivers/{form['id']}", headers=delegate_headers).status_code == 404


def test_deleting_a_signed_form_is_409_and_an_unsigned_one_is_204(
    client, admin_headers, delegate_headers
):
    signed = _form(client, admin_headers)
    _sign(client, signed["id"], delegate_headers, answers=_answers(signed))
    unsigned = _form(client, admin_headers, title="Second form")

    refused = client.delete(f"/api/admin/waivers/{signed['id']}", headers=admin_headers)
    assert refused.status_code == 409
    assert "signature" in refused.json()["message"]

    assert client.delete(f"/api/admin/waivers/{unsigned['id']}", headers=admin_headers).status_code == 204


# ----------------------------------------------------------------------- admin validity list


def test_the_signature_list_is_sorted_by_school_and_carries_the_typed_name(
    client, admin_headers, delegate_headers, advisor_headers, school
):
    form = _form(client, admin_headers, audience="both")
    _sign(client, form["id"], delegate_headers, name="Alex Rivera", answers=_answers(form))
    _sign(client, form["id"], advisor_headers, name="Dana Whitlock", answers=_answers(form))

    rows = client.get("/api/admin/waivers/signatures", headers=admin_headers).json()

    assert [row["role"] for row in rows] == ["advisor", "delegate"]
    assert {row["school"] for row in rows} == {school.school_name}
    assert [row["signatureName"] for row in rows] == ["Dana Whitlock", "Alex Rivera"]
    assert rows[0]["formTitle"] == "Medical & emergency release"
    assert "answers" not in rows[0]


def test_the_signature_list_filters_by_form_and_school(
    client, admin_headers, delegate_headers, school
):
    first = _form(client, admin_headers)
    second = _form(client, admin_headers, title="Another form")
    _sign(client, first["id"], delegate_headers, answers=_answers(first))
    _sign(client, second["id"], delegate_headers, answers=_answers(second))

    by_form = client.get(
        f"/api/admin/waivers/signatures?formId={first['id']}", headers=admin_headers
    ).json()
    assert [row["formTitle"] for row in by_form] == ["Medical & emergency release"]

    by_school = client.get(
        f"/api/admin/waivers/signatures?school={school.school_name}", headers=admin_headers
    ).json()
    assert len(by_school) == 2

    empty = client.get(
        "/api/admin/waivers/signatures?school=Nope High", headers=admin_headers
    ).json()
    assert empty == []


def test_the_signature_detail_carries_every_version(
    client, admin_headers, delegate_headers
):
    form = _form(client, admin_headers)
    _sign(client, form["id"], delegate_headers, answers=_answers(form))
    client.put(
        f"/api/admin/waivers/{form['id']}",
        json={
            **FORM,
            "questions": [{"label": "Only question", "type": "short", "required": False}],
            "confirmSigned": 1,
        },
        headers=admin_headers,
    )
    signature_id = client.get(
        "/api/admin/waivers/signatures", headers=admin_headers
    ).json()[0]["id"]

    detail = client.get(
        f"/api/admin/waivers/signatures/{signature_id}", headers=admin_headers
    ).json()

    assert [version["label"] for version in detail["versions"]] == ["v1", "v2"]
    assert detail["versions"][1]["isCurrent"] is True
    assert detail["signature"]["formVersion"] == 1
    assert detail["form"]["signatureCount"] == 1

    assert (
        client.get("/api/admin/waivers/signatures/999999", headers=admin_headers).status_code
        == 404
    )


def test_deleting_a_signature_lets_the_person_sign_again(
    client, admin_headers, delegate_headers
):
    form = _form(client, admin_headers)
    _sign(client, form["id"], delegate_headers, answers=_answers(form))
    signature_id = client.get(
        "/api/admin/waivers/signatures", headers=admin_headers
    ).json()[0]["id"]

    assert (
        client.delete(
            f"/api/admin/waivers/signatures/{signature_id}", headers=admin_headers
        ).status_code
        == 204
    )
    assert client.get("/api/waivers", headers=delegate_headers).json()[0]["status"] == "pending"
    assert _sign(client, form["id"], delegate_headers, answers=_answers(form)).status_code == 200

    assert (
        client.delete("/api/admin/waivers/signatures/999999", headers=admin_headers).status_code
        == 404
    )


# ----------------------------------------------------------------------- advisor roster


def test_the_advisor_roster_carries_the_waiver_counts(
    client, admin_headers, delegate_headers, advisor_headers
):
    form = _form(client, admin_headers)  # delegate audience only
    _sign(client, form["id"], delegate_headers, answers=_answers(form))

    entry = client.get("/api/advisor/delegates", headers=advisor_headers).json()["delegates"][0]

    assert entry["waivers"] == {"signed": 1, "total": 1}


# ----------------------------------------------------------------- multiple signatures


def test_a_form_accepts_multiple_labelled_signatures(client, admin_headers, delegate_headers):
    form = _form(
        client,
        admin_headers,
        title="Permission slip",
        signatures=[{"label": "Parent signature"}, {"label": "Student signature"}],
    )
    slots = {slot["label"]: slot["id"] for slot in form["signatures"]}

    response = client.post(
        f"/api/waivers/{form['id']}/sign",
        json={
            "signatures": {
                slots["Parent signature"]: "Dana Rivera",
                slots["Student signature"]: "Alex Rivera",
            },
            "answers": _answers(form),
        },
        headers=delegate_headers,
    )

    assert response.status_code == 200, response.text
    stored = client.get(
        f"/api/waivers/{form['id']}/signature", headers=delegate_headers
    ).json()
    assert [(row["label"], row["name"]) for row in stored["signatures"]] == [
        ("Parent signature", "Dana Rivera"),
        ("Student signature", "Alex Rivera"),
    ]

    listed = client.get("/api/admin/waivers/signatures", headers=admin_headers).json()
    assert [(row["label"], row["name"]) for row in listed[0]["signatures"]] == [
        ("Parent signature", "Dana Rivera"),
        ("Student signature", "Alex Rivera"),
    ]


def test_an_old_form_still_signs_with_one_signature_name(client, admin_headers, delegate_headers):
    form = _form(client, admin_headers)

    assert form["signatures"] == [{"id": "signature", "label": "Signature"}]
    assert _sign(client, form["id"], delegate_headers, answers=_answers(form)).status_code == 200
    stored = client.get(
        f"/api/waivers/{form['id']}/signature", headers=delegate_headers
    ).json()
    assert stored["signatureName"] == "Alex Rivera"
    assert stored["signatures"] == [
        {"id": "signature", "label": "Signature", "name": "Alex Rivera"}
    ]
