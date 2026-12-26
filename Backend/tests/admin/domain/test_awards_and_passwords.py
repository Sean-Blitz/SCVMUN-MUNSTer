"""Domain tests for ``core.domain.admin.awards`` (§8.5) and ``passwords``.

**Awards report.** A read over what chairs assigned. The rules are about exclusion: ``"None"``
is the frontend's "no award" marker, and a NULL assignment means nothing decided - neither is
an award. ``"Candidate"`` is kept, because a shortlist is a decision.

**Password confirmation.** Re-entering the signed-in account's password gates sensitive
actions such as the database export.
"""

import pytest

import core.security
from core.domain.admin import awards, passwords
from core.domain.errors import AccountMissing, PasswordRejected


# ---------------------------------------------------------------------------
# The award report
# ---------------------------------------------------------------------------


def test_the_report_is_empty_before_anything_is_assigned(db, factory, committee, school):
    factory.new_delegate(committee, school, country="France")

    assert awards.get_awards_overview(db).committees == []


def test_assignments_are_grouped_by_committee_in_order(db, factory, committee, school):
    unsc = factory.committee("UNSC")
    factory.new_delegate(committee, school, country="Spain", assigned_award="Best Delegate")
    factory.new_delegate(committee, school, country="France", assigned_award="Candidate")
    factory.new_delegate(unsc, school, country="Italy", assigned_award="Honorable Mention")

    result = awards.get_awards_overview(db)

    assert [(entry.committee, [(a.country, a.award) for a in entry.awards]) for entry in result.committees] == [
        (
            "DISEC",
            [("France", "Candidate"), ("Spain", "Best Delegate")],
        ),
        ("UNSC", [("Italy", "Honorable Mention")]),
    ]


def test_none_is_not_an_award(db, factory, committee, school):
    factory.new_delegate(committee, school, country="France", assigned_award="None")
    factory.new_delegate(committee, school, country="Spain", assigned_award="Candidate")

    result = awards.get_awards_overview(db)

    assert [entry.country for entry in result.committees[0].awards] == ["Spain"]


def test_an_unassigned_delegate_is_invisible(db, factory, committee, school):
    factory.new_delegate(committee, school, country="France")

    assert awards.get_awards_overview(db).committees == []


def test_a_committee_with_nothing_assigned_is_omitted(db, factory, committee, school):
    factory.new_delegate(committee, school, country="France", assigned_award="Best Delegate")
    factory.new_delegate(factory.committee("UNSC"), school, country="Italy")

    result = awards.get_awards_overview(db)

    assert [entry.committee for entry in result.committees] == ["DISEC"]


# ---------------------------------------------------------------------------
# Password confirmation (re-authentication for the database export)
# ---------------------------------------------------------------------------


def test_confirm_password_accepts_the_accounts_password(db, factory):
    account = factory.account(
        role="admin", password_hash=core.security.hash_password("Str0ng!pass")
    )

    passwords.confirm_password(db, account_id=account.id, password="Str0ng!pass")


def test_confirm_password_rejects_a_wrong_password(db, factory):
    account = factory.account(
        role="admin", password_hash=core.security.hash_password("Str0ng!pass")
    )

    with pytest.raises(PasswordRejected):
        passwords.confirm_password(db, account_id=account.id, password="not-the-password")


def test_confirm_password_refuses_an_unclaimed_account(db, factory):
    account = factory.account(role="admin", identifier="NO-PASSWORD")

    with pytest.raises(PasswordRejected):
        passwords.confirm_password(db, account_id=account.id, password="anything")


def test_confirm_password_reports_a_missing_account(db):
    with pytest.raises(AccountMissing):
        passwords.confirm_password(db, account_id=999_999, password="anything")
