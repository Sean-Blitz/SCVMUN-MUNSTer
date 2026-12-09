"""The service key that lets an admin CLI or integration authenticate without Turnstile.

The browser login is gated by Turnstile (see `core.captcha`), and a CLI cannot solve a
widget. This key is the carve-out: a caller that presents it as
``Authorization: Bearer <ADMIN_API_KEY>`` logs straight into the first admin account,
with no password and no human check. It is a server-side secret, exactly like
``TURNSTILE_SECRET`` - when it is empty the carve-out does not exist, which is the
default for development and the test suite.

Read at call time, not at import: `load_dotenv()` runs from `crud.db`, after this module
may already have been imported (the same import-order trap `core.captcha` documents).

Generate one with ``python -c "import secrets; print(secrets.token_urlsafe(32))"`` and
keep it in the environment of the API and the CLI only.
"""

import hmac
import os


def configured_key() -> str:
    """The key from the environment, or "" when the carve-out is not configured."""
    return os.getenv("ADMIN_API_KEY", "").strip()


def enabled() -> bool:
    """Whether an admin service key is configured at all."""
    return bool(configured_key())


def matches(token: str | None) -> bool:
    """Whether `token` is the configured key, compared without leaking its length/prefix.

    An unset key never matches, so forgetting the environment variable closes the
    carve-out instead of opening it.
    """
    key = configured_key()
    if not key or not token:
        return False
    return hmac.compare_digest(key, token)
