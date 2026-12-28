"""Apply the waiver retention policy as a one-shot CLI.

Run it from the API image, with the same environment as the API:

    docker compose run --rm --no-deps api \
      python -m crud.waiver_retention

That is a dry run: it prints the pinned conference date, cutoff, due state and counts and
changes nothing. Add ``--apply`` to archive active forms and delete every signed waiver
once the 14-day cutoff has passed. The scheduled host cron entry is the only caller that
passes ``--apply``; see deploy/WAIVER_RETENTION.md.

``WAIVER_RETENTION_ENABLED`` must be the literal ``true`` before ``--apply`` will run.
That flag is an operator's confirmation that the real conference date has been set, not a
schedule: installing the cron entry does not itself delete anything.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone

import core.audit
from core.domain import waiver_retention as retention
from crud.db import SessionLocal


def _utc_text(moment: datetime) -> str:
    return (
        moment.replace(tzinfo=timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def _print_plan(plan: retention.RetentionPlan) -> None:
    print(f"Conference start: {_utc_text(plan.conference_start)}")
    print(f"Retention cutoff: {_utc_text(plan.cutoff)}")
    print(f"Due: {'yes' if plan.due else 'no'}")
    print(f"Signed waivers: {plan.signature_count}")
    print(f"Active forms: {plan.active_form_count}")


def _print_result(result: retention.RetentionResult) -> None:
    if not result.plan.due:
        print(
            f"Waiver retention is not due until {_utc_text(result.plan.cutoff)}; "
            "nothing changed."
        )
        return
    if result.signatures_deleted or result.forms_archived:
        print(
            f"Deleted {result.signatures_deleted} signed waiver(s) and archived "
            f"{result.forms_archived} active form(s)."
        )
    else:
        print("The retention cutoff has passed, but there was nothing left to remove.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m crud.waiver_retention",
        description=(
            "Show, or apply, the 14-day post-conference waiver retention policy. "
            "The default is a read-only dry run."
        ),
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="archive active forms and delete signed waivers if the cutoff has passed",
    )
    args = parser.parse_args(argv)

    if args.apply and not retention.enabled():
        print(
            f"{retention.ENABLED_ENV} is not true; waiver retention is disabled. "
            "No changes were made."
        )
        return 0

    with SessionLocal() as db:
        try:
            if not args.apply:
                plan = retention.build_plan(db)
                _print_plan(plan)
                print("Dry run: no changes were made.")
                db.rollback()
                return 0

            result = retention.apply_due(db)
            if result is None:
                db.rollback()
                print("Another waiver retention run holds the database lock; skipped.")
                return 0

            db.commit()
            if result.signatures_deleted or result.forms_archived:
                # Written after the commit so the audit trail cannot claim a deletion
                # that was rolled back. Only counts and the cutoff are logged.
                core.audit.business(
                    "waiver.retention.purged",
                    actor=retention.ACTOR,
                    cutoff=_utc_text(result.plan.cutoff),
                    deleted=result.signatures_deleted,
                    archived=result.forms_archived,
                )
            _print_result(result)
            return 0
        except retention.WaiverRetentionScheduleError as exc:
            db.rollback()
            print(f"Waiver retention cannot run: {exc}.", file=sys.stderr)
            return 2
        except Exception as exc:
            db.rollback()
            print(f"Waiver retention failed: {exc}", file=sys.stderr)
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
