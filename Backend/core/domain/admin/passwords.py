"""Admin use case: confirm the signed-in account's password for sensitive actions.

Password recovery is not a separate operation. Reissuing a login hash
(`core.domain.admin.hashes`) also clears `password_hash` and revokes sessions, so the
holder registers again with the new code. This module only provides the password
re-entry check used before actions such as the database export.
"""

from sqlalchemy.orm import Session

import core.security
from core.domain import errors
from crud.database_schema import Account


def confirm_password(db: Session, *, account_id: int, password: str) -> None:
    """Re-check the signed-in account's password for a sensitive admin action.

    This mirrors the advisor hash reveal: a wrong password is a domain failure, not a dead
    session, so the endpoint can answer 403 and keep the caller signed in. An unclaimed
    account has no password to confirm, and a NULL hash verifies against nothing.
    """
    account = db.get(Account, account_id)
    if account is None:
        raise errors.AccountMissing()
    if not core.security.verify_password(password, account.password_hash):
        raise errors.PasswordRejected()
