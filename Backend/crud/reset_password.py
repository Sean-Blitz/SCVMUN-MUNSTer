"""Recover a locked-out account without the admin dashboard.

A hash and a password are two different columns: `accounts.identifier` is the code the
organisers handed out, `accounts.password_hash` is what its holder chose at first
registration. This tool prints the first and clears the second, which puts the account back
in the state it was created in - the holder then claims it again with "First-Time Register".

It uses the same use case the dashboard's "Reset password" button calls
(`core.domain.admin.passwords.reset_password`), so sessions are revoked and the reset is
written to the audit log; nothing here is a hand-written UPDATE.

Run it inside the API container, from the directory that holds compose.yaml:

    docker compose exec -T api python -m crud.reset_password            # list every account
    docker compose exec -T api python -m crud.reset_password --role admin
    docker compose exec -T api python -m crud.reset_password --id 3     # clear that password
    docker compose exec -T api python -m crud.reset_password --code AB12CD34

Listing is the default and changes nothing. `--id` and `--code` act immediately and print the
access code to claim the account with.
"""

import argparse
import sys

from sqlalchemy import select

from core.domain.admin import passwords
from core.domain.errors import AccountNotRegistered
from crud.database_schema import Account
from crud.db import SessionLocal

ACTOR = "cli:reset-password"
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
    print("To clear a password:  --id <ID>   or   --code <ACCESS CODE>")
    print("The holder then claims the account with 'First-Time Register' and picks a new one.")
    return accounts


def _reset(db, account: Account) -> int:
    try:
        result = passwords.reset_password(db, account_id=account.id, actor=ACTOR)
    except AccountNotRegistered:
        # Nothing to clear: the account never set a password, so it can be claimed already.
        print(
            f"{account.name} ({account.role}) has never registered, so there is no password "
            f"to clear.\nClaim it directly with 'First-Time Register' using: {account.identifier}"
        )
        return 0

    print()
    print(f'Password cleared for "{result.name}" ({result.role}).')
    print(f"Access code: {result.hash}")
    print()
    print("Next: on the login page enter that code, choose a new password, and press")
    print('"First-Time Register" - not "Log In".')
    print("Every session that account had is now signed out.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m crud.reset_password",
        description="List accounts, or clear one password so its holder can register again.",
    )
    parser.add_argument("--id", type=int, help="account id to reset")
    parser.add_argument("--code", help="access code (identifier) to reset")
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

        return _reset(db, account)
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
