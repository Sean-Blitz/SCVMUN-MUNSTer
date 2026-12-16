"""Domain tests for the Displays snapshot's batched checklist read.

The HTTP fan-out is gone once the endpoint exists, but a Python loop over
``_school_checklist`` would leave the same N+1 behind at the database. These tests pin the
batch's ordering/merge behaviour and that its query count does not grow with the number of
schools.
"""

from types import SimpleNamespace

from sqlalchemy import event

from core.domain.admin import schedule
from crud.database_schema import ChecklistProgress
from crud.db import engine


def _selects_during(call):
    """Run ``call`` and return the SELECT statements it issued."""
    statements = []

    def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(statement)

    event.listen(engine, "before_cursor_execute", before_cursor_execute)
    try:
        call()
    finally:
        event.remove(engine, "before_cursor_execute", before_cursor_execute)
    return statements


def test_every_school_gets_every_label_with_its_own_ticks(db, factory):
    alpha = factory.school(
        factory.account(role="advisor", name="Alpha Advisor"), name="Alpha High"
    )
    factory.school(factory.account(role="advisor", name="Zeta Advisor"), name="Zeta High")

    labels = schedule.replace_checklist(
        db,
        items=[
            SimpleNamespace(id=None, label="Submit position papers"),
            SimpleNamespace(id=None, label="Pay the fee"),
        ],
        actor="admin:1",
    ).items
    db.add(
        ChecklistProgress(
            school_id=alpha.account_id, item_id=labels[1].id, completed=True
        )
    )
    db.commit()

    rows = schedule.get_all_school_checklists(db)

    assert [row.school_name for row in rows] == ["Alpha High", "Zeta High"]
    assert [
        [(item.label, item.completed) for item in row.items] for row in rows
    ] == [
        [("Submit position papers", False), ("Pay the fee", True)],
        [("Submit position papers", False), ("Pay the fee", False)],
    ]


def test_the_batch_query_count_does_not_grow_with_the_number_of_schools(db, factory):
    factory.school(factory.account(role="advisor", name="One Advisor"), name="One High")

    one_school = _selects_during(lambda: schedule.get_all_school_checklists(db))

    for index in range(4):
        factory.school(
            factory.account(role="advisor", name=f"Advisor {index}"),
            name=f"School {index}",
        )

    five_schools = _selects_during(lambda: schedule.get_all_school_checklists(db))
    assert len(schedule.get_all_school_checklists(db)) == 5
    assert len(one_school) == len(five_schools) == 3
