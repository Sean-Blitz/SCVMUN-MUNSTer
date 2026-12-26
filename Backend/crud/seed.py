"""Insert the rows the migrated schema is useless without.

Run this once, after Alembic has created the tables and before the API is started for the
first time. It does not create or alter tables - migrations do that:

    alembic upgrade head
    python crud/seed.py        # from the Backend/ directory
    # or, equivalently:
    python -m crud.seed

It inserts the pinned "Conference Start" timeline event (whose time is the conference's
start and therefore the target of the header countdown), the seeded login-screen
button(s), and the starting Event Program document. Those rows are seeded rather than left
to the admin because the countdown, login screen and program page all assume they exist.
The rubrics and other documents are added too, when absent. Everything else is left empty:
accounts appear when an admin issues hashes (POST /admin/hashes) and each holder claims
theirs through POST /auth/register.

Every seed row is only inserted when it is missing, so re-running this script is safe and
never touches existing data. Only the *schema* is refused: if a table is missing, the
script exits with the command to run because `alembic upgrade head` is the one place that
creates tables (the same chain tests and production use).
"""

import os
import sys

# Allow `python crud/seed.py` as well as `python -m crud.seed`: when a script is
# run directly, sys.path[0] is its own directory (Backend/crud), so the `crud`,
# `core` and `schemas` packages would not resolve. Put Backend/ on the path.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import timedelta

from sqlalchemy import inspect, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import core.audit
import core.controls
from core.controls import CONFERENCE_START_LABEL
from core.domain.program_defaults import default_program_content

from crud.database_schema import Base, LoginLink, ProgramContent, Rubric, TimelineEvent
from crud.db import DATABASE_URL, engine, utcnow


def require_schema(bind) -> list[str]:
    """Confirm the migrations have created every table the models expect.

    This deliberately creates nothing. ``Base.metadata.create_all()`` used to run here,
    but it only knows how to add missing *tables* and silently skipped columns - so a
    deployment could look seeded while the API then failed on the missing column. Alembic
    is the single owner of DDL now, shared by the test suite and production.

    Shared with crud/bootstrap.py so both scripts fail the same way. Raises SystemExit
    with the command to run rather than a traceback: "not migrated yet" is an operator
    action, not a bug in this script.
    """
    try:
        existing = set(inspect(bind).get_table_names())
    except SQLAlchemyError as exc:
        raise SystemExit(f"Could not inspect the database: {exc}") from exc

    expected = sorted(Base.metadata.tables)
    missing = [name for name in expected if name not in existing]
    if missing:
        raise SystemExit(
            "The database schema is not ready: missing table(s) "
            + ", ".join(missing)
            + ". Run `alembic upgrade head` from Backend/ (in Docker: "
            "`docker compose run --rm migrate`) first."
        )

    return expected


def ensure_conference_start(bind, *, lead_days: int = 30) -> bool:
    """Insert the pinned Conference Start event if the timeline has none.

    `lead_days` only picks the placeholder date - the admin sets the real start from the
    Timeline tab, which is the one thing about this row that is editable. Returns whether a
    row was inserted, so callers can report it.

    Shared with crud/bootstrap.py so a bootstrapped database and a seeded one agree.
    """
    with Session(bind) as db:
        existing = db.scalars(
            select(TimelineEvent).where(TimelineEvent.pinned.is_(True))
        ).first()
        if existing is not None:
            return False

        db.add(
            TimelineEvent(
                phase="preConference",
                label=CONFERENCE_START_LABEL,
                starts_at=utcnow() + timedelta(days=lead_days),
                pinned=True,
            )
        )
        db.commit()
        return True


def ensure_rubrics(bind) -> list[str]:
    """Insert the two rubric documents if they are missing; return the kinds inserted.

    This is the upgrade path for the two lists that used to live only in
    `core/controls.py`: whatever was hand-written there becomes each rubric's starting
    document, and from then on an admin edits it over PUT /admin/rubrics. Both are empty
    today, so a fresh database and an upgraded one look the same - criteria-less, which the
    chair views already render as "not configured" rather than crashing.

    Shared with crud/bootstrap.py, like ensure_conference_start, so a bootstrapped database
    and a seeded one agree. Idempotent: an existing row is never touched, so a rubric an
    admin has edited cannot be reset by re-running this.
    """
    defaults = {
        "paper": list(core.controls.paper_rubric_data),
        "awards": list(core.controls.awards_rubric),
    }

    inserted: list[str] = []
    with Session(bind) as db:
        existing = set(db.scalars(select(Rubric.kind)).all())
        for kind, items in defaults.items():
            if kind in existing:
                continue
            db.add(Rubric(kind=kind, items=items, updated_at=utcnow()))
            inserted.append(kind)
        db.commit()

    return inserted


# The buttons the login screen starts with. "Main Website" is a conference-site link; its
# destination is edited from Admin -> Displays, so this URL is only the initial value.
DEFAULT_LOGIN_LINKS = (
    ("Main Website", "https://scvmun.com"),
)


def ensure_login_links(bind) -> list[str]:
    """Insert the seeded login-screen buttons if they are missing; return labels inserted.

    Idempotent by label: an existing button is never touched, so an admin's destination
    cannot be reset by re-running this. A pre-Alembic database already has the row from
    the historical deploy/migrations/2026-12-17-login-links.sql; it is left untouched.
    """
    inserted: list[str] = []
    with Session(bind) as db:
        existing = set(db.scalars(select(LoginLink.label)).all())
        for position, (label, url) in enumerate(DEFAULT_LOGIN_LINKS):
            if label in existing:
                continue
            db.add(LoginLink(label=label, url=url, position=position))
            inserted.append(label)
        db.commit()
    return inserted


def ensure_program_content(bind) -> bool:
    """Insert the starting Event Program document if the singleton row is missing.

    Idempotent: an existing row is never touched, so an admin's saved content cannot be
    reset by re-running the seed script. A deployment that never seeded the row still
    works because readers fall back to the same defaults until the first save.
    """
    with Session(bind) as db:
        if db.get(ProgramContent, 1) is not None:
            return False
        db.add(
            ProgramContent(
                id=1,
                content=default_program_content(),
                updated_at=utcnow(),
            )
        )
        db.commit()
        return True


def main() -> None:
    """Seed the rows the API needs; the tables themselves come from Alembic."""
    if not DATABASE_URL:
        # crud/db.py reads DATABASE_URL at import time, so reaching this point with
        # an empty value means Backend/crud/.env is missing that key.
        raise SystemExit(
            "DATABASE_URL is not set. Add it to Backend/crud/.env (see crud/db.py)."
        )

    target = engine.url.render_as_string(hide_password=True)
    print(f"Checking the schema in {target} ...")

    tables = require_schema(engine)

    print("Schema present: " + ", ".join(tables))

    if ensure_conference_start(engine):
        print(
            f"Seeded the pinned '{CONFERENCE_START_LABEL}' event "
            "(placeholder date - set the real time in the Timeline tab)."
        )
    else:
        print(f"'{CONFERENCE_START_LABEL}' already present.")

    if ensure_rubrics(engine):
        print(
            "Seeded the paper and awards rubrics "
            "(empty until an admin edits them in the dashboard)."
        )
    else:
        print("Paper and awards rubrics already present.")

    inserted_links = ensure_login_links(engine)
    if inserted_links:
        print("Seeded the login-screen button(s): " + ", ".join(inserted_links))
    else:
        print("Login-screen buttons already present.")

    if ensure_program_content(engine):
        print("Seeded the Event Program content (placeholder copy until an admin edits it).")
    else:
        print("Event Program content already present.")

    # Recorded only when the application has already created its log directory: running
    # this script as another user (root, say) must not leave root-owned 0600 log files
    # that the API then cannot append to.
    if core.audit.log_dir().is_dir():
        core.audit.technical("db.seeded", tables=len(Base.metadata.tables))


if __name__ == "__main__":
    main()
