"""Recover a locked-out account by reissuing its login hash.

`accounts.identifier` is the organisers' login code and `accounts.password_hash` is what
its holder chose at first registration. Reissuing replaces the code, clears the password
and deletes every session, so both old credentials stop working. The account returns to
the unclaimed state and its holder uses "First-Time Register" with the new code to pick a
new password.

The dashboard's Reissue buttons do this for delegates and chairs. This tool is the fallback
for any account, including advisors and admins, which have no role-specific button.

Run inside the API container, from the directory that holds compose.yaml:

    docker compose exec -T api python -m crud.reissue_hash            # list every account
    docker compose exec -T api python -m crud.reissue_hash --role admin
    docker compose exec -T api python -m crud.reissue_hash --id 3
    docker compose exec -T api python -m crud.reissue_hash --code AB12CD34

Listing is the default and changes nothing. `--id` and `--code` reissue immediately and
print the new access code.
"""

import argparse
import sys

from sqlalchemy import select

from core.domain.admin import hashes
from crud.database_schema import Account
from crud.db import SessionLocal

ACTOR = "cli:reissue-hash"
ROLES = ("delegate", "advisor", "chair", "admin")


def _describe(account: Account) -> str:
    state = "never registered" if account.password_hash is None else "password set"
    return (
        f"{account.id:>4}  {account.role:<8}  {account.name:<30}  "
        f"{state:<16}  {account.identifier}"
    )


def _print_accounts(db, role: str | None) -> list[Account]:
    statement = select(Account)
    if role:
        statement = statement.where(Account.role == role)
    accounts = db.scalars(statement.order_by(Account.role, Account.id)).all()

    if not accounts:
        print(f"No accounts{' with role ' + role if role else ''}.")
        return []

    print()
    print(f"{'ID':>4}  {'ROLE':<8}  {'NAME':<30}  {'STATE':<16}  ACCESS CODE")
    print("-" * 92)
    for account in accounts:
        print(_describe(account))
    print()
    print("To reissue a hash:  --id <ID>   or   --code <ACCESS CODE>")
    print("The old hash and password stop working, and the new code is printed.")
    return accounts


def _reissue(db, account: Account) -> int:
    result = hashes.reissue_account_hash(db, account_id=account.id, actor=ACTOR)

    print()
    print(f'Hash reissued for "{account.name}" ({account.role}).')
    print(f"Access code: {result.hash}")
    print()
    print("The old hash and password no longer work, and every session is signed out.")
    print("Next: on the login page enter that code, choose a new password, and press")
    print('"First-Time Register" - not "Log In".')
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m crud.reissue_hash",
        description="List accounts, or reissue one login hash and clear its password.",
    )
    parser.add_argument("--id", type=int, help="account id to reissue")
    parser.add_argument("--code", help="current access code (identifier) to reissue")
    parser.add_argument("--role", choices=ROLES, help="only list this role")
    args = parser.parse_args(argv)

    if args.id is not None and args.code:
        print("Use either --id or --code, not both.", file=sys.stderr)
        return 2

    db = SessionLocal()
    try:
        if args.id is None and not args.code:
            _print_accounts(db, args.role)
            return 0

        if args.id is not None:
            account = db.get(Account, args.id)
            if account is None:
                print(f"No account with id {args.id}.", file=sys.stderr)
                return 1
        else:
            account = db.scalars(
                select(Account).where(Account.identifier == args.code.strip())
            ).first()
            if account is None:
                print(f"No account with access code {args.code!r}.", file=sys.stderr)
                return 1

        if args.role and account.role != args.role:
            print(
                f"Account {account.id} has role '{account.role}', not '{args.role}'; refusing.",
                file=sys.stderr,
            )
            return 1

        return _reissue(db, account)
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
