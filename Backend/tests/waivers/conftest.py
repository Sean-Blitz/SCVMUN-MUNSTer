"""Fixtures for the waiver tests.

The signer routes need a delegate and an advisor (both in the root conftest); the admin
routes need an admin header, which the admin suite owns. Duplicated here rather than
imported, because a fixture defined in ``tests/admin/conftest.py`` is not visible from
``tests/waivers/``.
"""

import pytest


@pytest.fixture()
def admin(factory):
    """An admin account; the identifier is generated, so several tests can hold one."""
    return factory.account(role="admin", name="Admin Person")


@pytest.fixture()
def admin_headers(factory, admin):
    return factory.headers(admin)
