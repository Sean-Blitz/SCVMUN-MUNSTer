import os
from dotenv import load_dotenv; load_dotenv()  # Load environment variables from .env file
from typing import Optional, List, Dict, Any
from sqlalchemy import (
    BigInteger, String, Integer, Boolean, Float, ForeignKey, CheckConstraint, Index,
    LargeBinary, UniqueConstraint, Date, create_engine, false, func, true,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import JSONB
from datetime import date, datetime

class Base(DeclarativeBase):
    pass

class Account(Base):
    """Identity and credentials for every role. One row per person who can log in.

    The profile tables (Delegates, Chairs, School) hang off this table one-to-one:
    each of them uses its account_id as its own primary key, so the database
    guarantees exactly one profile row per account.

    `identifier` is the opaque string typed at the login screen (the pre-issued
    "hash" from the organizers). `password_hash` is NULL until the account is
    claimed through /auth/register, which means "is this account registered?" is
    simply `password_hash IS NOT NULL`.
    """
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    identifier: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(50), nullable=False)  # 'delegate', 'advisor', 'chair', 'admin'
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_login: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

class AuthSession(Base):
    """An active login. One row per token, so one account can be signed in on many devices.

    `token_hash` holds a hash of the issued token rather than the token itself, so a
    database leak does not hand over live sessions. It is looked up on every
    authenticated request, hence the index. Deleting a row logs that device out;
    `ondelete="CASCADE"` clears an account's sessions with the account.
    """
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(nullable=False)

class School(Base):
    __tablename__ = "schools"

    # The advisor's account. This doubles as the school's primary key, which is what
    # makes this table one-to-one with Account.
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True)

    school_name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    school_address: Mapped[str] = mapped_column(String(200), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    zip_code: Mapped[str] = mapped_column(String(10), nullable=False)
    advisor_name: Mapped[str] = mapped_column(String(100), nullable=False)
    advisor_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    advisor_email: Mapped[str] = mapped_column(String(100), nullable=False)
    head_delegate_name: Mapped[str] = mapped_column(String(100), nullable=False)
    head_delegate_email: Mapped[str] = mapped_column(String(100), nullable=False)
    head_delegate_phone: Mapped[str] = mapped_column(String(20), nullable=False)

    invoiceURL: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    payment_status: Mapped[str] = mapped_column(String(50), nullable=False)  # e.g., 'paid', 'partially paid', 'unpaid'

    delegates = relationship("Delegates", backref="school", cascade="all, delete-orphan")

class Committees(Base):
    """One committee: its name, plus what it is about.

    The name is the primary key because every other table points at a committee *by name*
    (`delegates.committee`, `chairs.committee_name`, `broadcasts.committee_name`), which is
    also why renaming one has to repoint those rows in a single transaction - nothing here
    cascades on update.

    `committee_type` and `topic` are optional: a committee is usable the moment it has a
    name, but the admin needs somewhere to record whether it is a General Assembly body or a
    crisis committee, and what it is debating. The legacy CLI sent a per-delegate
    `committeeType` that had no column to land in; this is where that value belongs, once per
    committee rather than once per delegate.

    `double_delegation` says every delegation in this committee is a pair of delegates
    sharing one sign-in. The `delegates` table still has one row per *delegation*, not per
    person: the flag is what tells every delegate count that each row represents two people.
    It defaults to false so committees created before the setting existed keep reading as
    single delegations (the migration also adds the column with that default).
    """
    __tablename__ = "committees"

    committee_name: Mapped[str] = mapped_column(String(100), primary_key=True)
    committee_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    topic: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    double_delegation: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    chairs = relationship("Chairs", backref="committee", cascade="all, delete-orphan")
    delegates = relationship("Delegates", backref="committee_record", cascade="all, delete-orphan")

class Broadcast(Base):
    """An admin-authored line shown to delegates: an announcement, or a conference link.

    `kind` decides which strip a row belongs to. A NULL `committee_name` means the row
    goes to every delegate; otherwise it goes only to delegates in that committee.

    The caps that keep a delegate's bar and link strip from overflowing
    (2 global + 1 committee announcement, 2 global + 3 committee links) live in the
    admin endpoints, not here: "how many are allowed" counts only the rows whose
    schedule window covers the moment of the request, which a CHECK constraint cannot
    express. The schema's job is one row per published line.

    `starts_at` NULL means "live immediately"; `ends_at` NULL means "no planned end".
    Deleting a row removes it outright: announcements carry no history and no
    soft-delete flag.
    """
    __tablename__ = "broadcasts"
    __table_args__ = (
        # Every read is "this kind + this committee (or global) + in window", so one
        # composite index serves both the delegate query and the admin list; a
        # kind-only lookup uses its prefix.
        Index("ix_broadcasts_kind_committee", "kind", "committee_name"),
        CheckConstraint("kind IN ('announcement', 'link')", name="ck_broadcasts_kind"),
        CheckConstraint(
            "ends_at IS NULL OR starts_at IS NULL OR ends_at > starts_at",
            name="ck_broadcasts_window",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # 'announcement' | 'link'
    body: Mapped[str] = mapped_column(String(300), nullable=False)  # announcement text, or the link's label
    url: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)  # links only
    committee_name: Mapped[Optional[str]] = mapped_column(
        ForeignKey("committees.committee_name", ondelete="CASCADE"), nullable=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # display order within the strip
    starts_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    ends_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)

class LoginLink(Base):
    """A button shown in the blue strip at the top of the login screen.

    `url` is either an absolute http(s) address (another conference site) or a path on
    this site, such as `/program` for the event program. The row is seeded with "Main
    Website"; an admin edits its destination from the Displays tab. `position` orders
    the row of buttons.
    """
    __tablename__ = "login_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    url: Mapped[str] = mapped_column(String(300), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

class ProgramContent(Base):
    """The Event Program's editable content document, stored as one JSONB row.

    The page is read and written whole from Admin -> Event Program, and its lists
    (directors, schedule days, committees, ...) are nested and edited as one document.
    Keeping it in JSONB avoids a table per kind of list and means adding a new text section
    later needs no migration beyond the fallback in `core.domain.program`.

    There is exactly one logical row, `id = 1`. A missing row means "never edited", in
    which case readers fall back to the in-code default content; the first save inserts
    the row. Images are not here: the document references `program_images.id` and the
    bytes live on disk (see `core/program_images.py`).
    """
    __tablename__ = "program_content"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    content: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    # The Admin -> Event Program "Display program" switch. True preserves the page that
    # existed before the switch was added; turning it off makes GET /api/program answer
    # with the short "not released yet" response instead of the document.
    released: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    updated_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    updated_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)


class ProgramImage(Base):
    """Metadata for one image uploaded to the Event Program.

    The file name is generated and the original name is kept only for display, exactly as
    with position papers. A row is referenced by id from `program_content.content`; the
    public URL is derived from that id by the API rather than stored.
    """
    __tablename__ = "program_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    file_name: Mapped[str] = mapped_column(String(300), nullable=False)
    original_name: Mapped[str] = mapped_column(String(300), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

class Chairs(Base):
    __tablename__ = "chairs"

    # The chair's account. Doubles as this table's primary key (one-to-one with Account).
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True)

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    committee_name: Mapped[str] = mapped_column(String(100), ForeignKey("committees.committee_name"), nullable=False)
    email: Mapped[str] = mapped_column(String(100), nullable=False)

class Delegates(Base):
    __tablename__ = "delegates"

    # The delegate's account. Doubles as this table's primary key (one-to-one with Account).
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True)

    country: Mapped[str] = mapped_column(String(100), nullable=False)
    committee: Mapped[str] = mapped_column(String(100), ForeignKey("committees.committee_name"), nullable=False)
    school_id: Mapped[int] = mapped_column(ForeignKey("schools.account_id"), nullable=False)
    # ↑ references the owning advisor's account, which is the schools table's primary key

    # Note: regarding papers, they should not be able to be re-submitted after the grade has been given.
    paper_status: Mapped[str] = mapped_column(String(100), nullable=False, default="unsubmitted") # i.e. 'unsubmitted', 'submitted', 'graded'
    position_papers: Mapped[List["Uploads"]] = relationship(back_populates="delegate", cascade="all, delete-orphan")
    paper_grade: Mapped[Optional[str]] = mapped_column(String(100), nullable=True) # i.e. "18/20"
    paper_comments: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    paper_rubric_grade: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)

    assigned_award: Mapped[str] = mapped_column(String(100), nullable=False, default="None")
    # i.e. "Candidate | Verbal Commendation | Honorable Mention | Outstanding Delegate | Best Delegate | Best Research | None"
    overall_rubric_scores: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    # Float, not Integer: the total is the sum of the rubric level scores and the API
    # treats it as a number (AwardDelegate.totalScore), so a fractional mark must not be
    # silently rounded on the way in.
    overall_total_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)


class Uploads(Base):
    """Represents a file upload by a delegate. Every time a delegate uploads a new position paper, a new record is created here. The file itself is stored in the filesystem, and the path is recorded in this table."""
    __tablename__ = "position_papers"

    upload_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    delegate_id: Mapped[int] = mapped_column(Integer, ForeignKey("delegates.account_id"), nullable=False)
    upload_time: Mapped[datetime] = mapped_column(nullable=False, server_default=func.now())
    file_name: Mapped[str] = mapped_column(String(256), nullable=False)
    file_path: Mapped[str] = mapped_column(String(256), nullable=False)
    # The actual URL returned to the frontend will be constructed by here, done through signed URL.

    delegate: Mapped["Delegates"] = relationship("Delegates", back_populates="position_papers")


class ConferenceChecklist(Base):
    """One line of the conference-wide action checklist.

    Shared by every school, not stored per school: the steps ("submit position papers",
    "pay the conference fee") are the same for everyone, and an admin edits them once.
    `position` is explicit so the panel has a stable order.

    Whether a line is *ticked* is not here - that is per school, in ChecklistProgress.
    The pair is why the admin route reconciles lines by `id` rather than deleting and
    re-inserting them: a line's id is what its schools' progress rows point at.
    """
    __tablename__ = "conference_checklist"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class ChecklistProgress(Base):
    """Whether one school has ticked one checklist line.

    Separate from ConferenceChecklist because the labels are shared but progress is not:
    Lincoln paying its invoice must not tick Rival's box. A pair with no row reads as
    "not done", so the table only ever holds ticks that were set (or explicitly cleared).
    Both foreign keys cascade, so removing a school or a checklist line takes its progress
    rows with it.
    """
    __tablename__ = "checklist_progress"

    school_id: Mapped[int] = mapped_column(
        ForeignKey("schools.account_id", ondelete="CASCADE"), primary_key=True
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("conference_checklist.id", ondelete="CASCADE"), primary_key=True
    )
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)


class TimelineEvent(Base):
    """One dated point on the conference schedule, shared by every committee.

    Universal rather than per committee: every chair's overview shows the same run of
    show. `phase` splits it into the run-up and the conference itself, which the chair
    dashboard renders as two lists.

    There is no completion flag and no per-chair tick - an event's state is derived from
    the clock. That is also why ordering matters: the view treats each event's time as
    the start of a window that runs until the next event, so rows are read in ascending
    `starts_at` order and the last pre-conference event bridges into the first
    during-conference one.

    `starts_at` is naive UTC like every other timestamp column (see crud/db.utcnow); the
    chair response marks it as UTC so a browser does not read it as local time.
    """
    __tablename__ = "timeline_events"
    __table_args__ = (
        CheckConstraint(
            "phase IN ('preConference', 'duringConference')", name="ck_timeline_phase"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    phase: Mapped[str] = mapped_column(String(20), nullable=False)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(nullable=False)

    # True for the single "Conference Start" row, whose time is the conference's start and
    # therefore the target of the header countdown. It can be re-dated but not deleted or
    # renamed; PUT /admin/timeline enforces that. Seeded by crud/seed.py.
    pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())


class Rubric(Base):
    """One conference-wide rubric, stored as a single JSON document.

    `kind` is the primary key: `'paper'` holds flat `{id, label, maxScore}` criteria (the
    shape GET /chair/rubric publishes) and `'awards'` holds `{id, label, levels[]}` (the
    shape GET /chair/awards/rubric publishes).

    Stored as one JSONB array rather than a criteria table on purpose: a rubric is read as
    a whole and written as a whole, nothing ever queries by criterion, and `levels` is
    nested - normalising it would buy nothing and cost a join on every grading request.
    The editor sends the array back verbatim (PUT /admin/rubrics).

    `id` inside the array is load-bearing: every stored mark is filed under it
    (`delegates.paper_rubric_grade`, `delegates.overall_rubric_scores`), which is why the
    admin endpoint refuses a save that would drop an id already being graded.

    A missing row means "never edited": readers fall back to the in-code defaults in
    core.controls, so a database seeded before this table existed behaves as it used to.
    """
    __tablename__ = "rubrics"

    kind: Mapped[str] = mapped_column(String(20), primary_key=True)  # 'paper' | 'awards'
    items: Mapped[List[Dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    updated_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    # Who saved it last, as `role:id` (core.audit.actor). The audit log holds the history;
    # this is only what the editor's footer shows.
    updated_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)


class WaiverForm(Base):
    """One waiver a role must sign, stored as a single JSON document.

    `questions` is JSONB for the same reason the rubrics are: a form is read and written
    whole, nothing queries by question, and the admin edits it as one array. Each question
    keeps a generated id that is never regenerated, because answers are keyed by it.

    `versions` is the audit trail of the form itself: every structural edit appends a
    snapshot `{version, label, savedAt, questions}`, so an admin can read what somebody
    actually agreed to. `version` is the current one; a signature carries the version it
    was signed under.
    """

    __tablename__ = "waiver_forms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    # The statement shown right above the signature: what signing agrees to. Separate from
    # `description` because it belongs at the end of the form, next to the act of signing.
    agreement: Mapped[str] = mapped_column(String(2000), nullable=False, default="")
    # 'delegate' | 'advisor' | 'both' - assignment is by role only.
    audience: Mapped[str] = mapped_column(String(20), nullable=False, default="delegate")
    questions: Mapped[List[Dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    # Ordered signature slots: [{"id": "sig_...", "label": "Parent signature"}]. A form with
    # no slots (rows created before this feature) reads as one label, "Signature".
    signature_slots: Mapped[List[Dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    versions: Mapped[List[Dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # A date, not a timestamp: "due 2026-12-05" means the same thing in every timezone.
    due_at: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    updated_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    signatures: Mapped[List["WaiverSignature"]] = relationship(
        back_populates="form", cascade="all, delete-orphan"
    )


class WaiverSignature(Base):
    """One person's signature on one form.

    Unique per (form, account): a resubmission updates the row rather than adding a second
    one, and the previous submission is appended to `amendments` so the original is never
    lost. `signed_at` stays the first signature; `amended_at` is the latest resubmission.

    The answers, typed names and amendment history are not plaintext columns. They are one
    encrypted JSON document in `encrypted_payload`, encrypted with a random 256-bit key
    stored (itself encrypted under WAIVER_MASTER_KEY) in `wrapped_data_key`. Reading the
    participant data means going through `core.waiver_crypto`; deleting this row also
    destroys that signature's key.
    """

    __tablename__ = "waiver_signatures"
    __table_args__ = (
        UniqueConstraint("form_id", "account_id", name="uq_waiver_signature_form_account"),
        Index("ix_waiver_signatures_form", "form_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    form_id: Mapped[int] = mapped_column(
        ForeignKey("waiver_forms.id", ondelete="CASCADE"), nullable=False
    )
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False
    )
    form_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    signed_at: Mapped[datetime] = mapped_column(nullable=False)
    amended_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    # AES-256-GCM envelope around this signature's random data-encryption key, itself
    # encrypted under WAIVER_MASTER_KEY. Never stores the plaintext data key.
    wrapped_data_key: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    # The encrypted JSON document containing answers, signature name, signature values and
    # amendment history. The format is versioned by core.waiver_crypto.
    encrypted_payload: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)

    form: Mapped["WaiverForm"] = relationship(back_populates="signatures")


class AnnouncementImage(Base):
    """Metadata for an image uploaded for a full-screen announcement.

    Bytes live under ANNOUNCEMENT_IMAGE_DIR, following the Event Program pattern. A row
    starts unlinked (a staged upload) and is attached by an announcement save. Alt text is
    filled when it is attached.
    """
    __tablename__ = "announcement_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    content_type: Mapped[str] = mapped_column(String(30), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    alt: Mapped[str] = mapped_column(String(200), nullable=False, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Announcement(Base):
    """One live full-screen announcement.

    `revision` changes only when the reader-visible content (body, image, image alt text)
    changes. Audience-only edits preserve it so existing readers are not reprompted.
    """
    __tablename__ = "announcements"
    __table_args__ = (
        UniqueConstraint("image_id", name="uq_announcements_image"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    body_markdown: Mapped[str] = mapped_column(String(4000), nullable=False)
    image_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("announcement_images.id", ondelete="SET NULL"), nullable=True
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)


class AnnouncementRole(Base):
    """Which non-admin role sees an announcement.

    `role` is UNIQUE, so the database itself allows at most one live announcement per role.
    """
    __tablename__ = "announcement_roles"
    __table_args__ = (
        CheckConstraint("role IN ('delegate', 'advisor', 'chair')", name="ck_announcement_roles_role"),
        UniqueConstraint("role", name="uq_announcement_roles_role"),
    )

    announcement_id: Mapped[int] = mapped_column(
        ForeignKey("announcements.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(20), primary_key=True)


class AnnouncementAck(Base):
    """The last revision an account accepted for one announcement and role.

    One row per account and role; a later acknowledgement replaces the stored revision.
    Rows for a role are removed when that role is taken out of the audience, so re-adding it
    prompts the user again. The account id, not a session, is the tracking key.
    """
    __tablename__ = "announcement_acknowledgements"
    __table_args__ = (
        CheckConstraint("role IN ('delegate', 'advisor', 'chair')", name="ck_announcement_ack_role"),
        Index("ix_announcement_ack_account", "account_id"),
    )

    announcement_id: Mapped[int] = mapped_column(
        ForeignKey("announcements.id", ondelete="CASCADE"), primary_key=True
    )
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(20), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    acknowledged_at: Mapped[datetime] = mapped_column(server_default=func.now())


class WebEvent(Base):
    """One traffic event: a page view or a successful login.

    Append-only on purpose. `sessions` is not a login history (logout deletes the row, and
    dropping a hash deletes all of the account's sessions), so a login gets its own row
    here. Visits are reported by the browser beacon; the server has no view of the SPA's
    client-side navigation otherwise.

    Timestamps are naive UTC like every other table, and the dashboard groups them into
    days in the time zone the admin picks. `visitor_hash` is an HMAC of a random browser id
    plus the UTC day, so daily unique counts work without raw IPs or a durable identifier.
    There is deliberately no FK to `accounts`: login history outlives the account, and
    `role` is the snapshot the dashboard needs.
    """
    __tablename__ = "web_events"
    __table_args__ = (
        CheckConstraint("kind IN ('visit', 'login')", name="ck_web_events_kind"),
        Index("ix_web_events_kind_time", "kind", "occurred_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)
    visitor_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    path: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    role: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    method: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
