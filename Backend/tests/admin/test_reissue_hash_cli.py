"""Tests for the ``crud.reissue_hash`` recovery CLI."""

from sqlalchemy import select

import core.security
from crud import reissue_hash
from crud.database_schema import Account, AuthSession


def test_the_cli_reissues_by_id_and_prints_the_new_code(db, factory, capsys):
    account = factory.account(
        role="advisor",
        identifier="CLI-ADVISOR",
        password_hash=core.security.hash_password("Str0ng!pass"),
    )
    factory.headers(account)

    exit_code = reissue_hash.main(["--id", str(account.id)])

    output = capsys.readouterr().out
    db.expire_all()
    refreshed = db.get(Account, account.id)
    assert exit_code == 0
    assert refreshed.identifier != "CLI-ADVISOR"
    assert refreshed.identifier in output
    assert refreshed.password_hash is None
    assert db.scalars(
        select(AuthSession).where(AuthSession.account_id == account.id)
    ).all() == []


def test_the_cli_reissues_by_current_code(db, factory):
    account = factory.account(role="admin", identifier="CLI-CODE")

    assert reissue_hash.main(["--code", "CLI-CODE"]) == 0

    db.expire_all()
    assert db.get(Account, account.id).identifier != "CLI-CODE"
