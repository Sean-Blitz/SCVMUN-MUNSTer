"""Waiver retention: remove signed submissions after the conference grace period.

The policy is anchored to the single pinned "Conference Start" timeline row:

    cutoff = conference_start + 14 days
    eligible = now >= cutoff

Once eligible, every ``waiver_signatures`` row is deleted and every active
``waiver_forms`` row is archived. Form definitions, their version history and accounts are
kept. The signature row also contains its wrapped encryption key, so deleting it removes
both the ciphertext and that signature's key.

This module provides the policy, not the schedule. The deployment runs it through a
host-level cron job and the CLI in ``crud.waiver_retention``; no API worker owns a timer,
so adding more API containers cannot create more purge jobs.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.orm import Session

from crud.database_schema import TimelineEvent, WaiverForm, WaiverSignature
from crud.db import utcnow

RETENTION_DAYS = 14
ENABLED_ENV = "WAIVER_RETENTION_ENABLED"
ACTOR = "system:waiver-retention"

# PostgreSQL advisory-lock namespace. The two-int form avoids relying on hashtext() and
# is shared only by this job. The lock is transaction-scoped, so a crashed process
# releases it when its connection closes.
LOCK_NAMESPACE = 0x5343564D  # "SCVM"
LOCK_OBJECT = 0x57415652  # "WAVR"


class WaiverRetentionScheduleError(RuntimeError):
    """The pinned conference date is missing or ambiguous; retention must not guess."""


@dataclass(frozen=True)
class RetentionPlan:
    """What the job would do at a given instant."""

    conference_start: datetime
    cutoff: datetime
    due: bool
    signature_count: int
    active_form_count: int


@dataclass(frozen=True)
class RetentionResult:
    """What one apply run did (or would do)."""

    plan: RetentionPlan
    signatures_deleted: int = 0
    forms_archived: int = 0


def enabled() -> bool:
    """Whether the operator has armed the scheduled job.

    Missing or any value other than the literal ``true`` (case-insensitive) means off.
    The schedule being installed is not enough: this is the deliberate assertion that the
    conference date in the Timeline tab is real and the retention policy should apply.
    """
    return os.getenv(ENABLED_ENV, "").strip().lower() == "true"


def _conference_start(db: Session) -> datetime:
    rows = db.scalars(
        select(TimelineEvent).where(TimelineEvent.pinned.is_(True))
    ).all()
    if not rows:
        raise WaiverRetentionScheduleError(
            "no pinned Conference Start event exists; set it in the admin Timeline tab"
        )
    if len(rows) != 1:
        raise WaiverRetentionScheduleError(
            f"{len(rows)} pinned timeline events exist; exactly one is required"
        )
    return rows[0].starts_at


def _count(db: Session, model) -> int:
    return int(db.scalar(select(func.count()).select_from(model)) or 0)


def build_plan(db: Session, *, now: datetime | None = None) -> RetentionPlan:
    """Read the date and the counts without changing anything."""
    moment = now or utcnow()
    conference_start = _conference_start(db)
    cutoff = conference_start + timedelta(days=RETENTION_DAYS)
    return RetentionPlan(
        conference_start=conference_start,
        cutoff=cutoff,
        due=moment >= cutoff,
        signature_count=_count(db, WaiverSignature),
        active_form_count=int(
            db.scalar(
                select(func.count())
                .select_from(WaiverForm)
                .where(WaiverForm.active.is_(True))
            )
            or 0
        ),
    )


def _try_lock(db: Session) -> bool:
    return bool(
        db.scalar(
            text(
                "SELECT pg_try_advisory_xact_lock(:namespace, :object)"
            ),
            {"namespace": LOCK_NAMESPACE, "object": LOCK_OBJECT},
        )
    )


def apply_due(db: Session, *, now: datetime | None = None) -> RetentionResult | None:
    """Apply the policy inside the caller's transaction.

    Returns ``None`` when another retention run holds the advisory lock. The caller must
    commit on success (or roll back on failure); the transaction-scoped lock is released
    at that point. A run before the cutoff changes nothing but still returns the plan.
    """
    if not _try_lock(db):
        return None

    moment = now or utcnow()
    plan = build_plan(db, now=moment)
    if not plan.due:
        return RetentionResult(plan=plan)

    archived = db.execute(
        update(WaiverForm)
        .where(WaiverForm.active.is_(True))
        .values(active=False, updated_at=moment, updated_by=ACTOR)
        .execution_options(synchronize_session=False)
    ).rowcount
    deleted = db.execute(
        delete(WaiverSignature).execution_options(synchronize_session=False)
    ).rowcount

    return RetentionResult(
        plan=plan,
        signatures_deleted=int(deleted or 0),
        forms_archived=int(archived or 0),
    )
