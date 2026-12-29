"""Tests for the 14-day waiver retention policy and its one-shot CLI."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import text

import core.audit
from core.domain import waiver_retention as retention
from core.domain import waivers
from crud.database_schema import TimelineEvent, WaiverForm, WaiverSignature
from crud.db import SessionLocal, utcnow
from crud.waiver_retention import main as retention_main
from schemas.request_models import WaiverFormInput

QUESTIONS = [{"label": "Emergency contact", "type": "short", "required": True}]
START = datetime(2026, 12, 1, 9, 0, 0)


def _pin(db, starts_at=START):
    db.add(
        TimelineEvent(
            phase="preConference",
            label="Conference Start",
            starts_at=starts_at,
            pinned=True,
        )
    )
    db.commit()


def _form(db, title="Medical release"):
    return waivers.create_form(
        db,
        WaiverFormInput(
            title=title,
            audience="delegate",
            questions=QUESTIONS,
        ),
        actor="admin:1",
    )


def _sign(db, form, account_id):
    question_id = form.questions[0].id
    return waivers.sign_waiver(
        db,
        form.id,
        account_id,
        "delegate",
        signature_name="Alex Rivera",
        answers={question_id: "Dana Rivera"},
        actor="delegate:1",
    )


def test_the_fourteenth_day_is_the_cutoff_and_before_it_nothing_changes(db, delegate):
    _pin(db)
    form = _form(db)
    _sign(db, form, delegate.account_id)

    early = retention.apply_due(db, now=START + timedelta(days=14) - timedelta(seconds=1))
    db.commit()

    assert early is not None
    assert early.plan.due is False
    assert early.signatures_deleted == early.forms_archived == 0
    assert db.query(WaiverSignature).count() == 1
    assert db.get(WaiverForm, form.id).active is True

    due = retention.apply_due(db, now=START + timedelta(days=14))
    db.commit()
    db.expire_all()

    assert due is not None
    assert due.plan.due is True
    assert due.signatures_deleted == 1
    assert db.query(WaiverSignature).count() == 0


def test_apply_deletes_signatures_and_archives_every_active_form(db, delegate):
    _pin(db)
    signed_form = _form(db)
    unsigned_form = _form(db, title="Second form")
    _sign(db, signed_form, delegate.account_id)

    result = retention.apply_due(db, now=START + timedelta(days=14))
    db.commit()
    db.expire_all()

    assert result is not None
    assert result.signatures_deleted == 1
    assert result.forms_archived == 2
    assert db.query(WaiverSignature).count() == 0
    assert db.get(WaiverForm, signed_form.id).active is False
    assert db.get(WaiverForm, unsigned_form.id).active is False
    # Forms and their version history are retained.
    assert db.get(WaiverForm, signed_form.id).version == 1
    assert db.get(WaiverForm, signed_form.id).versions
    assert db.get(WaiverForm, signed_form.id).updated_by == retention.ACTOR


def test_a_second_run_is_a_no_op(db, delegate):
    _pin(db)
    form = _form(db)
    _sign(db, form, delegate.account_id)
    retention.apply_due(db, now=START + timedelta(days=14))
    db.commit()
    db.expire_all()

    again = retention.apply_due(db, now=START + timedelta(days=15))
    db.commit()

    assert again is not None
    assert again.signatures_deleted == 0
    assert again.forms_archived == 0


def test_moving_the_conference_start_later_postpones_the_purge(db, delegate):
    _pin(db)
    form = _form(db)
    _sign(db, form, delegate.account_id)
    event = db.query(TimelineEvent).one()
    event.starts_at = START + timedelta(days=10)
    db.commit()

    result = retention.apply_due(db, now=START + timedelta(days=14))
    db.commit()

    assert result is not None
    assert result.plan.due is False
    assert db.query(WaiverSignature).count() == 1
    assert db.get(WaiverForm, form.id).active is True


def test_a_missing_or_ambiguous_pinned_date_fails_closed(db):
    with pytest.raises(retention.WaiverRetentionScheduleError):
        retention.build_plan(db, now=START)

    _pin(db)
    _pin(db)
    with pytest.raises(retention.WaiverRetentionScheduleError):
        retention.build_plan(db, now=START)


def test_another_run_holding_the_advisory_lock_makes_this_run_skip(db, delegate):
    _pin(db)
    form = _form(db)
    _sign(db, form, delegate.account_id)

    blocker = SessionLocal()
    try:
        assert blocker.scalar(
            text("SELECT pg_try_advisory_xact_lock(:namespace, :object)"),
            {"namespace": retention.LOCK_NAMESPACE, "object": retention.LOCK_OBJECT},
        )
        assert (
            retention.apply_due(db, now=START + timedelta(days=14)) is None
        )
        db.rollback()
    finally:
        blocker.rollback()
        blocker.close()

    assert db.query(WaiverSignature).count() == 1
    assert db.get(WaiverForm, form.id).active is True


def test_a_failed_delete_rolls_back_the_form_archival(db, delegate, monkeypatch):
    _pin(db)
    form = _form(db)
    _sign(db, form, delegate.account_id)

    original_execute = db.execute

    def fail_on_delete(statement, *args, **kwargs):
        if type(statement).__name__ == "Delete":
            raise RuntimeError("simulated delete failure")
        return original_execute(statement, *args, **kwargs)

    monkeypatch.setattr(db, "execute", fail_on_delete)
    with pytest.raises(RuntimeError, match="simulated delete failure"):
        retention.apply_due(db, now=START + timedelta(days=14))
    db.rollback()
    db.expire_all()

    assert db.query(WaiverSignature).count() == 1
    assert db.get(WaiverForm, form.id).active is True


def test_the_deployment_flag_must_be_the_literal_true(monkeypatch):
    monkeypatch.setenv(retention.ENABLED_ENV, "true")
    assert retention.enabled() is True

    for value in ("", "false", "1", "yes"):
        monkeypatch.setenv(retention.ENABLED_ENV, value)
        assert retention.enabled() is False


def test_the_cli_apply_refuses_unless_the_flag_is_armed(
    db, delegate, monkeypatch, capsys
):
    _pin(db, starts_at=utcnow() - timedelta(days=15))
    form = _form(db)
    _sign(db, form, delegate.account_id)
    monkeypatch.setenv(retention.ENABLED_ENV, "false")

    code = retention_main(["--apply"])
    db.expire_all()

    assert code == 0
    assert "disabled" in capsys.readouterr().out
    assert db.query(WaiverSignature).count() == 1
    assert db.get(WaiverForm, form.id).active is True


def test_the_cli_dry_run_can_inspect_a_disabled_deployment(
    db, delegate, monkeypatch, capsys
):
    _pin(db, starts_at=utcnow() - timedelta(days=15))
    form = _form(db)
    _sign(db, form, delegate.account_id)
    monkeypatch.setenv(retention.ENABLED_ENV, "false")

    code = retention_main([])
    output = capsys.readouterr().out
    db.expire_all()

    assert code == 0
    assert "Due: yes" in output
    assert "Signed waivers: 1" in output
    assert "Dry run: no changes were made." in output
    assert db.query(WaiverSignature).count() == 1
    assert db.get(WaiverForm, form.id).active is True


def test_the_cli_apply_deletes_and_writes_one_summary_audit_line(
    db, delegate, monkeypatch, capsys
):
    _pin(db, starts_at=utcnow() - timedelta(days=15))
    form = _form(db)
    _sign(db, form, delegate.account_id)
    before = core.audit.read("business")
    monkeypatch.setenv(retention.ENABLED_ENV, "true")

    code = retention_main(["--apply"])
    written = core.audit.read("business")[len(before):]
    db.expire_all()

    assert code == 0
    assert "Deleted 1 signed waiver(s)" in capsys.readouterr().out
    assert db.query(WaiverSignature).count() == 0
    assert db.get(WaiverForm, form.id).active is False
    assert "waiver.retention.purged" in written
    assert "deleted=1" in written
    assert "archived=1" in written
    assert "Alex Rivera" not in written
    assert "Dana Rivera" not in written


def test_the_cli_reports_a_schedule_error_and_changes_nothing(
    db, monkeypatch, capsys
):
    monkeypatch.setenv(retention.ENABLED_ENV, "true")

    code = retention_main(["--apply"])

    assert code == 2
    assert "Conference Start" in capsys.readouterr().err
    assert db.query(WaiverSignature).count() == 0
