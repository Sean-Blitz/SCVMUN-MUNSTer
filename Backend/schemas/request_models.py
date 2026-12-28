"""
Request body schemas for the SCVMUN Platform API.

Field names are camelCase to match the JSON the frontend actually sends
(see Frontend-API-Contract.md and Frontend/src/views/).
"""

from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, Field

# Bounds here mirror the VARCHAR limits in crud/database_schema.py. They exist so an
# over-long value is rejected with a readable 422 instead of reaching Postgres, which
# raises a DataError and came back as a 500 (SQLite silently ignored the limits, which is
# why this was invisible for so long).
#
# The split of responsibilities: these are *storage* limits, so they live in the model.
# Business rules that need their own wording - a blank checklist label, a duplicate line,
# an unsupported payment_status, a delegate triple that is not three items - stay in the
# endpoints, where they can return the 400 the admin UI already expects.
HASH_MAX = 100         # accounts.identifier
NAME_MAX = 100         # accounts.name, committees.committee_name, most people/place names
LABEL_MAX = 200        # conference_checklist.label, timeline_events.label
COUNTRY_MAX = 100      # delegates.country
PASSWORD_MAX = 200     # never stored raw; a cap keeps Argon2 from hashing megabytes

# One item of [committee, country]; the committee's type is not part of a delegate row, and
# every item is a committee-sized name, so they all share the committee limit.
AssignmentValue = Annotated[str, Field(max_length=NAME_MAX)]


class LoginRequest(BaseModel):
    hash: Annotated[str, Field(max_length=HASH_MAX)]
    password: Annotated[str, Field(max_length=PASSWORD_MAX)]


class VerifyHashesRequest(BaseModel):
    password: Annotated[str | None, Field(max_length=PASSWORD_MAX)] = None


class PasswordConfirmationRequest(BaseModel):
    """The signed-in account's password, re-entered for a sensitive action."""

    password: Annotated[str | None, Field(max_length=PASSWORD_MAX)] = None


class GradeSubmissionRequest(BaseModel):
    delegateId: int
    scores: dict[str, float]
    totalScore: Annotated[str, Field(max_length=100)]  # "<earned>/<max>", e.g. "18/20"
    comments: Annotated[str, Field(max_length=500)] = ""  # delegates.paper_comments


class AwardAssignmentRequest(BaseModel):
    delegateId: int
    assignedAward: Annotated[str, Field(max_length=NAME_MAX)]  # delegates.assigned_award
    scores: dict[str, float]
    totalScore: float


# --- Admin: hash management ---
# Bodies for the /admin/hashes routes, ported from the legacy CLI app
# (schemas/incoming_models.py). Field names are camelCase like the rest of the
# frontend-facing API.


class SchoolRequest(BaseModel):
    """A new school and the advisor account that comes with it.

    Every field except `payment_status` and `invoiceURL` is required: the school row has
    NOT NULL columns for them, and an advisor cannot be reached without a phone or email.
    """
    school_name: Annotated[str, Field(max_length=100)]
    school_address: Annotated[str, Field(max_length=200)]
    city: Annotated[str, Field(max_length=100)]
    state: Annotated[str, Field(max_length=100)]
    zip_code: Annotated[str, Field(max_length=10)]
    advisor_name: Annotated[str, Field(max_length=100)]
    advisor_phone: Annotated[str, Field(max_length=20)]
    advisor_email: Annotated[str, Field(max_length=100)]
    head_delegate_name: Annotated[str, Field(max_length=100)]
    head_delegate_email: Annotated[str, Field(max_length=100)]
    head_delegate_phone: Annotated[str, Field(max_length=20)]
    # The allowed values are checked in POST /admin/schools so the admin UI gets the 400
    # listing them, rather than a generic validation message.
    payment_status: Annotated[str, Field(max_length=50)] = "unpaid"
    invoiceURL: Annotated[str | None, Field(max_length=300)] = None


class SchoolUpdateRequest(BaseModel):
    """Partial edit of one school: only the fields present in the JSON are applied.

    Every field is optional so the view can PATCH just what changed; sending `null` for
    `invoiceURL` clears it, while `null` for any other field is rejected by the endpoint
    because those columns are NOT NULL.
    """

    school_name: Annotated[str | None, Field(max_length=100)] = None
    school_address: Annotated[str | None, Field(max_length=200)] = None
    city: Annotated[str | None, Field(max_length=100)] = None
    state: Annotated[str | None, Field(max_length=100)] = None
    zip_code: Annotated[str | None, Field(max_length=10)] = None
    advisor_name: Annotated[str | None, Field(max_length=100)] = None
    advisor_phone: Annotated[str | None, Field(max_length=20)] = None
    advisor_email: Annotated[str | None, Field(max_length=100)] = None
    head_delegate_name: Annotated[str | None, Field(max_length=100)] = None
    head_delegate_email: Annotated[str | None, Field(max_length=100)] = None
    head_delegate_phone: Annotated[str | None, Field(max_length=20)] = None
    payment_status: Annotated[str | None, Field(max_length=50)] = None
    invoiceURL: Annotated[str | None, Field(max_length=300)] = None


class DelegateUpdateRequest(BaseModel):
    """Partial edit of one delegate's assignment.

    The hash is not here on purpose: it is reissued through
    POST /admin/hashes/regenerate/delegate rather than typed by hand.
    """

    country: Annotated[str | None, Field(max_length=100)] = None
    committee: Annotated[str | None, Field(max_length=100)] = None


class CommitteeRequest(BaseModel):
    """A new committee. Only the name is required; type and topic can be filled in later.

    `double_delegation` opts the whole committee into pairs of delegates sharing one
    sign-in; it is off unless the admin ticks it.
    """

    committee_name: Annotated[str, Field(max_length=100)]
    committee_type: Annotated[str | None, Field(max_length=50)] = None
    topic: Annotated[str | None, Field(max_length=200)] = None
    double_delegation: bool = False


class CommitteeUpdateRequest(BaseModel):
    """Partial edit of a committee. `null` clears `committee_type` or `topic`.

    `double_delegation` is a plain boolean: omit it to leave the setting alone, or send
    `false` to turn it back into a single delegation.
    """

    committee_name: Annotated[str | None, Field(max_length=100)] = None
    committee_type: Annotated[str | None, Field(max_length=50)] = None
    topic: Annotated[str | None, Field(max_length=200)] = None
    double_delegation: bool | None = None


class ChairRequest(BaseModel):
    """A new chair account for a committee.

    No password: the account is created with `password_hash` NULL and the chair claims the
    minted hash through "First-Time Register", exactly as an advisor does.
    """

    name: Annotated[str, Field(max_length=100)]
    email: Annotated[str, Field(max_length=100)]


class ChairUpdateRequest(BaseModel):
    """Partial edit of a chair's profile."""

    name: Annotated[str | None, Field(max_length=100)] = None
    email: Annotated[str | None, Field(max_length=100)] = None


class ChairHashRequest(BaseModel):
    """Identify a chair whose hash should be reissued, by account id."""

    account_id: int


class NewHashRequest(BaseModel):
    """
    Delegates to create, keyed by a display name such as "1".

    Each value is positional: [committee, country]. The legacy CLI shape that put a
    committee type between them ([committee, committeeType, country]) is still accepted -
    that item has no column and is ignored.
    """
    school_name: Annotated[str, Field(max_length=100)]
    # A row's arity is checked in the endpoint (its message names the offending delegate);
    # only the per-string storage limit belongs here.
    finalAssignments: dict[str, list[AssignmentValue]]


class DelegateHashRequest(BaseModel):
    """Identify a single delegate by committee and country."""

    committee: Annotated[str, Field(max_length=NAME_MAX)]
    country: Annotated[str, Field(max_length=COUNTRY_MAX)]


# --- Admin: announcements & conference links ---
# Bodies for the /admin/broadcasts routes. Timestamps are naive UTC, like the columns
# they land in (see crud/db.utcnow).


class BroadcastRequest(BaseModel):
    """Create one announcement or conference link."""

    kind: Annotated[str, Field(max_length=20)]  # 'announcement' | 'link'
    body: Annotated[str, Field(max_length=300)]
    url: Annotated[str | None, Field(max_length=300)] = None
    committee_name: Annotated[str | None, Field(max_length=100)] = None  # null = every delegate
    position: int = 0  # display order within the strip
    starts_at: datetime | None = None  # null = live immediately
    ends_at: datetime | None = None  # null = no planned end


class BroadcastUpdateRequest(BaseModel):
    """
    Partial edit of one broadcast: only the fields present in the JSON are applied.

    `kind` is fixed at creation, so changing a line between the announcement bar and
    the link strip means deleting it and creating it again.
    """

    body: Annotated[str | None, Field(max_length=300)] = None
    url: Annotated[str | None, Field(max_length=300)] = None
    committee_name: Annotated[str | None, Field(max_length=100)] = None
    position: int | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None


# --- Admin: full-screen announcements ---------------------------------------------------


class AnnouncementCreateRequest(BaseModel):
    roles: list[str]
    bodyMarkdown: Annotated[str, Field(max_length=4000)]
    imageId: int | None = None
    imageAlt: Annotated[str | None, Field(max_length=200)] = None


class AnnouncementUpdateRequest(BaseModel):
    """Partial edit. Omitted fields are unchanged; imageId null removes the image."""

    expectedRevision: int
    roles: list[str] | None = None
    bodyMarkdown: Annotated[str | None, Field(max_length=4000)] = None
    imageId: int | None = None
    imageAlt: Annotated[str | None, Field(max_length=200)] = None


class AnnouncementAcknowledgeRequest(BaseModel):
    revision: int


class LoginLinkUpdateRequest(BaseModel):
    """Partial edit of one login-screen button; omitted fields keep their value."""

    label: Annotated[str | None, Field(max_length=80)] = None
    url: Annotated[str | None, Field(max_length=300)] = None


class LoginLinkCreateRequest(BaseModel):
    """A new button at the top of the login screen."""

    label: Annotated[str, Field(max_length=80)]
    url: Annotated[str, Field(max_length=300)]


# --- Admin: conference checklist ---


class ChecklistItemRequest(BaseModel):
    """
    One checklist line for the labels editor.

    `id` is omitted for a new line. Existing lines must send their id back, because that
    id is what every school's progress row points at - the server updates lines in place
    rather than replacing them, so ticking survives an edit.
    """

    id: int | None = None
    # Length, blank and duplicate rules live in the endpoint: they return the 400 the
    # contract documents, with messages the editor's toast shows as-is.
    label: Annotated[str, Field(max_length=LABEL_MAX)]


class ChecklistUpdateRequest(BaseModel):
    """The whole conference-wide checklist, in display order: lines not listed are removed."""

    items: list[ChecklistItemRequest]


class ChecklistProgressUpdate(BaseModel):
    """
    One line to tick or untick for a school.

    Identify the line by `id`, or by `label` when driving this from a script and reading
    the labels from GET /admin/schools/{id}/checklist. Send exactly one of the two.
    """

    id: int | None = None
    label: str | None = None
    completed: bool


class BulkChecklistProgressRequest(BaseModel):
    """The same ticks applied to many schools at once.

    `school_ids` omitted (or null) means **every** school, which is the dashboard's
    "select all schools" case. The lines follow the same id-or-label rules as the
    single-school update.
    """

    school_ids: list[int] | None = None
    items: list[ChecklistProgressUpdate]


class ChecklistProgressRequest(BaseModel):
    """A partial update: lines not listed keep whatever state they already have."""

    items: list[ChecklistProgressUpdate]


# --- Admin: conference timeline ---


class TimelineEventRequest(BaseModel):
    """One dated point on the conference schedule.

    `starts_at` is naive UTC (no timezone suffix), like every other timestamp the API
    accepts; an aware value is rejected rather than silently shifted.
    """

    phase: Annotated[str, Field(max_length=20)]  # 'preConference' | 'duringConference'
    label: Annotated[str, Field(max_length=LABEL_MAX)]
    starts_at: datetime


class TimelineUpdateRequest(BaseModel):
    """The whole timeline: the editor replaces it in one request, in any order (the
    server sorts by time)."""

    events: list[TimelineEventRequest]


# --- Admin: conference-wide rubrics (§8.11) ---------------------------------------------
# The two rubrics are whole documents: the editor sends the complete array and the server
# replaces the stored one, the same way PUT /admin/timeline takes the whole schedule.
#
# These models own *shape* only - types, lengths, a positive maximum, at least one level.
# The rules that need a sentence the admin can act on (a repeated id, a blank label) are
# enforced in core/domain/admin/rubrics.py, which is where the rest of the API keeps its
# wording.

MAX_RUBRIC_CRITERIA = 50
MAX_RUBRIC_LEVELS = 20
RUBRIC_LABEL_MAX = 200
RUBRIC_DESCRIPTION_MAX = 500


class PaperRubricCriterionInput(BaseModel):
    """One criterion of the position-paper rubric.

    Mirrors `response_models.GradingRubricCriterion`. `id` stays `int | str` because that is
    what the response allows and what existing stored marks may be filed under; it must not
    change once marks exist, which the endpoint refuses.
    """

    id: str | int
    label: Annotated[str, Field(max_length=RUBRIC_LABEL_MAX)]
    # Zero or negative would make the criterion ungradeable and poison the total.
    maxScore: Annotated[float, Field(gt=0)]


class RubricLevelInput(BaseModel):
    """One score level of an awards criterion, e.g. 4 / "Outstanding" / "…"."""

    score: float
    label: Annotated[str, Field(max_length=RUBRIC_LABEL_MAX)]
    description: Annotated[str, Field(max_length=RUBRIC_DESCRIPTION_MAX)] = ""


class AwardsRubricCriterionInput(BaseModel):
    """One criterion of the awards rubric, mirroring `AwardsRubricCriterion`.

    At least one level is required: the awards view derives the criterion's maximum from
    its levels, so a level-less criterion has no range to score.
    """

    id: str | int
    label: Annotated[str, Field(max_length=RUBRIC_LABEL_MAX)]
    levels: Annotated[
        list[RubricLevelInput], Field(min_length=1, max_length=MAX_RUBRIC_LEVELS)
    ]


class RubricUpdateRequest(BaseModel):
    """Replace one or both rubrics.

    An omitted key is left untouched, so the paper editor and the awards editor cannot
    overwrite each other; `[]` explicitly empties a rubric. Sending neither is a 400.
    """

    paper: Annotated[
        list[PaperRubricCriterionInput] | None, Field(max_length=MAX_RUBRIC_CRITERIA)
    ] = None
    awards: Annotated[
        list[AwardsRubricCriterionInput] | None, Field(max_length=MAX_RUBRIC_CRITERIA)
    ] = None


# --- waivers -------------------------------------------------------------------------


class WaiverQuestionInput(BaseModel):
    """One question. `id` is omitted on creation and sent back verbatim on edit, because
    stored answers are keyed by it."""

    id: Annotated[str | None, Field(max_length=40)] = None
    label: Annotated[str, Field(min_length=1, max_length=300)]
    type: Annotated[str, Field(pattern="^(short|long)$")] = "short"
    required: bool = False


class WaiverSignatureSlotInput(BaseModel):
    """One signature line. `id` is kept on edit so stored names stay attached to their line."""

    id: Annotated[str | None, Field(max_length=40)] = None
    label: Annotated[str, Field(min_length=1, max_length=120)]


class WaiverFormInput(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=120)]
    description: Annotated[str, Field(max_length=1000)] = ""
    agreement: Annotated[str, Field(max_length=2000)] = ""
    audience: Annotated[str, Field(pattern="^(delegate|advisor|both)$")] = "delegate"
    dueAt: date | None = None
    questions: Annotated[list[WaiverQuestionInput], Field(min_length=1, max_length=30)]
    # Omitted means "one signature labelled Signature" on create, and "keep existing" on update.
    signatures: Annotated[list[WaiverSignatureSlotInput], Field(max_length=10)] = []


class WaiverFormUpdate(WaiverFormInput):
    """`confirmSigned` must equal the current signer count when the questions changed."""

    confirmSigned: int | None = None


class WaiverSignRequest(BaseModel):
    # `signatureName` is the single-signature shorthand kept for older clients; `signatures`
    # maps each form signature slot id to the typed name.
    signatureName: Annotated[str, Field(max_length=120)] = ""
    signatures: dict[str, str] = {}
    answers: dict[str, str] = {}


class WaiverActiveRequest(BaseModel):
    active: bool


# --- Event Program ---------------------------------------------------------------------
# Admin -> Event Program sends the whole document back on save. The limits are generous
# enough for a long welcome letter while still keeping one request from becoming an
# unbounded JSON document. Image references carry only the `program_images.id` and alt
# text; the public URL is derived by the API.

PROGRAM_TITLE_MAX = 200
PROGRAM_BODY_MAX = 20000
PROGRAM_NAME_MAX = 200
PROGRAM_ROLE_MAX = 200
PROGRAM_IMAGE_ALT_MAX = 300
PROGRAM_PLACEHOLDER_MAX = 2000
PROGRAM_MEMBER_LIMIT = 100
PROGRAM_DAY_LIMIT = 20
PROGRAM_ITEM_LIMIT = 100
PROGRAM_COMMITTEE_LIMIT = 100
PROGRAM_RESTAURANT_LIMIT = 50
PROGRAM_RESTAURANT_DESCRIPTION_MAX = 5000
PROGRAM_MAP_URL_MAX = 2000


class ProgramImageInput(BaseModel):
    """One reference to an uploaded program image."""

    id: int
    alt: Annotated[str, Field(max_length=PROGRAM_IMAGE_ALT_MAX)] = ""


class ProgramMemberInput(BaseModel):
    """One entry in a Directors or Special Thanks list."""

    name: Annotated[str, Field(max_length=PROGRAM_NAME_MAX)] = ""
    role: Annotated[str, Field(max_length=PROGRAM_ROLE_MAX)] = ""


class ProgramTextSectionInput(BaseModel):
    """A text box: title, body, optional member list and optional top/bottom images."""

    title: Annotated[str, Field(max_length=PROGRAM_TITLE_MAX)] = ""
    body: Annotated[str, Field(max_length=PROGRAM_BODY_MAX)] = ""
    members: Annotated[list[ProgramMemberInput], Field(max_length=PROGRAM_MEMBER_LIMIT)] = []
    topImage: ProgramImageInput | None = None
    bottomImage: ProgramImageInput | None = None


class ProgramScheduleItemInput(BaseModel):
    """One line in a schedule day."""

    time: Annotated[str, Field(max_length=100)] = ""
    title: Annotated[str, Field(max_length=300)] = ""
    location: Annotated[str, Field(max_length=300)] = ""


class ProgramScheduleDayInput(BaseModel):
    """One day of the schedule, with its own optional top/bottom images."""

    title: Annotated[str, Field(max_length=PROGRAM_TITLE_MAX)] = ""
    date: Annotated[str, Field(max_length=PROGRAM_TITLE_MAX)] = ""
    topImage: ProgramImageInput | None = None
    bottomImage: ProgramImageInput | None = None
    items: Annotated[list[ProgramScheduleItemInput], Field(max_length=PROGRAM_ITEM_LIMIT)] = []


class ProgramCommitteeInput(BaseModel):
    """One committee in the room-map dropdown."""

    name: Annotated[str, Field(max_length=PROGRAM_NAME_MAX)] = ""
    image: ProgramImageInput | None = None
    pingUrl: Annotated[str, Field(max_length=PROGRAM_MAP_URL_MAX)] = ""


class ProgramCommitteeMapInput(BaseModel):
    title: Annotated[str, Field(max_length=PROGRAM_TITLE_MAX)] = ""
    placeholder: Annotated[str, Field(max_length=PROGRAM_PLACEHOLDER_MAX)] = ""
    committees: Annotated[
        list[ProgramCommitteeInput], Field(max_length=PROGRAM_COMMITTEE_LIMIT)
    ] = []


class ProgramRestaurantItemInput(BaseModel):
    """One nearby restaurant: a name, a map ping link and a paragraph of description."""

    name: Annotated[str, Field(max_length=PROGRAM_NAME_MAX)] = ""
    description: Annotated[str, Field(max_length=PROGRAM_RESTAURANT_DESCRIPTION_MAX)] = ""
    pingUrl: Annotated[str, Field(max_length=PROGRAM_MAP_URL_MAX)] = ""


class ProgramRestaurantsInput(BaseModel):
    title: Annotated[str, Field(max_length=PROGRAM_TITLE_MAX)] = ""
    items: Annotated[
        list[ProgramRestaurantItemInput], Field(max_length=PROGRAM_RESTAURANT_LIMIT)
    ] = []


class ProgramContentRequest(BaseModel):
    """The whole Event Program document, exactly as Admin -> Event Program edits it."""

    conferenceName: Annotated[str, Field(max_length=PROGRAM_TITLE_MAX)] = ""
    letter: ProgramTextSectionInput = Field(default_factory=ProgramTextSectionInput)
    specialThanks: ProgramTextSectionInput = Field(default_factory=ProgramTextSectionInput)
    directors: ProgramTextSectionInput = Field(default_factory=ProgramTextSectionInput)
    schedule: Annotated[list[ProgramScheduleDayInput], Field(max_length=PROGRAM_DAY_LIMIT)] = []
    committeeMap: ProgramCommitteeMapInput = Field(default_factory=ProgramCommitteeMapInput)
    guestSpeaker: ProgramTextSectionInput = Field(default_factory=ProgramTextSectionInput)
    fundraiser: ProgramTextSectionInput = Field(default_factory=ProgramTextSectionInput)
    importantNotes: ProgramTextSectionInput = Field(default_factory=ProgramTextSectionInput)
    restaurants: ProgramRestaurantsInput = Field(default_factory=ProgramRestaurantsInput)


class ProgramReleaseRequest(BaseModel):
    """The Admin -> Event Program "Display program" switch."""

    released: bool


class VisitRequest(BaseModel):
    """One client-reported page view from the SPA beacon.

    The browser id is a random value from localStorage, never an account identifier. The
    path is a router path (no query string); the server rejects /admin and /api paths, so
    an admin viewing the dashboard cannot inflate the count.
    """

    visitorId: Annotated[str, Field(max_length=100)]
    path: Annotated[str, Field(max_length=200)]
