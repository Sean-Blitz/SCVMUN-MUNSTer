"""
Response body schemas for the SCVMUN Platform API.

Every model here mirrors a shape in Frontend-API-Contract.md. Declaring them as
`response_model` means FastAPI validates outgoing data and publishes the contract
at /docs, so a drift between backend and frontend shows up as a 500 here rather
than as a silently blank panel in the UI.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

# --- Auth ---


class User(BaseModel):
    name: str
    role: str  # 'delegate' | 'advisor' | 'chair' | 'admin'


class LoginResponse(BaseModel):
    user: User
    token: str


# --- Delegate ---


class DelegateInfo(BaseModel):
    """The delegate's own assignment, plus the two things that describe the committee.

    `committeeTopic` and `chairs` come from the committee row rather than the delegate, but
    they are what a delegate needs to make sense of their assignment: what the body is
    debating, and who is running it. `chairs` is empty when none has been assigned yet - the
    dashboard renders that as "Undecided" rather than as a blank line.
    """
    committee: str = ""
    country: str = ""
    committeeTopic: str = ""
    chairs: list[str] = []


class ConferenceLink(BaseModel):
    text: str
    url: str


class GradedCriterion(BaseModel):
    """One rubric criterion, joined with the mark the chair awarded it."""

    id: int | str
    label: str
    score: float
    maxScore: float


class PositionPaper(BaseModel):
    status: str = "unsubmitted"  # 'unsubmitted' | 'submitted' | 'graded'
    score: int | str = ""  # display string, e.g. "18/20"
    feedback: str = ""  # the chair's written comments
    instructions: list[str] = []
    criteria: list[GradedCriterion] = []  # empty until the paper is graded


class DelegateAssignmentResponse(BaseModel):
    announcements: list[str] = []
    delegate: DelegateInfo
    conferenceLinks: list[ConferenceLink] = []
    positionPaper: PositionPaper


# --- Advisor ---


class AdvisorWaiverSummary(BaseModel):
    """How many of this delegate's waivers are signed, for the overview column."""

    signed: int = 0
    total: int = 0


class AdvisorDelegate(BaseModel):
    id: int
    country: str
    committee: str
    paperStatus: str  # 'unsubmitted' | 'submitted' | 'graded'
    paperGrade: str | None = None
    hash: str
    registered: bool
    # True when the committee is double delegation: this row is one sign-in for two
    # delegates, so the advisor's total counts it twice.
    doubleDelegation: bool = False
    waivers: AdvisorWaiverSummary = AdvisorWaiverSummary()


class AdvisorDelegatesResponse(BaseModel):
    delegates: list[AdvisorDelegate]
    total: int


class SchoolInfo(BaseModel):
    name: str = ""
    address: str = ""
    city: str = ""
    state: str = ""
    zip: str = ""
    advisorName: str = ""
    advisorEmail: str = ""
    advisorPhone: str = ""
    headDelegateName: str = ""
    headDelegateEmail: str = ""
    headDelegatePhone: str = ""


class BillingInfo(BaseModel):
    invoiceUrl: str = ""
    paymentStatus: str = "unpaid"  # 'paid' | 'partially paid' | 'unpaid'


class ChecklistItem(BaseModel):
    """One line of the advisor's checklist: the shared label plus this school's tick."""

    label: str
    completed: bool = False


class AdvisorSchoolResponse(BaseModel):
    school: SchoolInfo
    billing: BillingInfo
    checklist: list[ChecklistItem] = []


# --- Chair ---


class TimelineEvent(BaseModel):
    label: str
    timestamp: str  # ISO-8601; the frontend parses this to derive event status


class Timeline(BaseModel):
    preConference: list[TimelineEvent] = []
    duringConference: list[TimelineEvent] = []


class CommitteeOverviewResponse(BaseModel):
    chairName: str
    committeeName: str
    # Both are optional on the committee row, so they arrive as "" rather than null: the chair
    # view prints them as they are and falls back to its own wording when they are empty.
    committeeType: str = ""
    topic: str = ""
    # True when every delegation in this committee is a pair sharing one sign-in. The two
    # delegate counters below are already doubled when it is set.
    doubleDelegation: bool = False
    delegatesRegistered: int
    totalDelegates: int
    papersGraded: int
    totalPapersSubmitted: int
    timeline: Timeline


class GradingRubricCriterion(BaseModel):
    id: int | str
    label: str
    maxScore: float


class GradingDelegate(BaseModel):
    """One row of the chair's grading roster.

    There is no `pdfUrl` on purpose: an iframe cannot send the Authorization header, so
    the view fetches /chair/papers/{id}/download as a blob through the API client and
    previews the object URL it gets back.
    """

    id: int
    country: str
    committee: str
    status: str  # 'unsubmitted' | 'submitted' | 'graded'
    submissionDate: str = ""  # ISO-8601 with a UTC offset; empty when nothing was uploaded
    totalScore: str = ""  # display string, e.g. "18/20"
    scores: dict[str, float] = {}
    comments: str = ""
    # Decided on the awards view, shown here so a chair grading the paper can see it.
    assignedAward: str = "None"


class RubricLevel(BaseModel):
    score: float
    label: str
    description: str = ""


class AwardsRubricCriterion(BaseModel):
    id: int | str
    label: str
    levels: list[RubricLevel]


class RubricResponse(BaseModel):
    """Both rubrics, as PUT /admin/rubrics returns them after a save.

    The same two shapes the chair endpoints publish, so the admin editor reads exactly what
    the graders will see - the save response is a re-read, not an echo of the request.
    """
    paper: list[GradingRubricCriterion] = []
    awards: list[AwardsRubricCriterion] = []


class AwardDelegate(BaseModel):
    id: int
    country: str
    committee: str
    assignedAward: str = "None"
    scores: dict[str, float] = {}
    totalScore: float | None = None
    # The position paper behind the award decision. `paperStatus` is what the backend
    # checks before an official award is accepted; `paperScore` is the chair's grade, empty
    # until the paper has been graded.
    paperStatus: str = "unsubmitted"  # 'unsubmitted' | 'submitted' | 'graded'
    paperScore: str = ""  # display string, e.g. "18/20"


# --- Admin ---


class CommitteeCount(BaseModel):
    committee: str
    # Already multiplied by 2 for a double-delegation committee: this is the number of
    # delegate people in the committee, not the number of sign-ins.
    count: int
    doubleDelegation: bool = False


class StorageUsage(BaseModel):
    usedGb: float
    totalGb: float


class DowntimeEvent(BaseModel):
    id: int
    # Legacy, pre-formatted fields. The admin view rendered these verbatim before the
    # dashboard needed local-day grouping; they stay so an older frontend keeps working.
    startTime: str
    endTime: str
    duration: str
    reason: str
    # Canonical machine-readable values, shared by admin and public views. A browser can
    # bucket these into its own local days without guessing the year or timezone.
    startIso: str
    endIso: str
    durationSeconds: int


class PublicDowntimeEvent(BaseModel):
    """One recorded outage in the public Site Status response."""

    id: int
    startIso: str
    endIso: str
    durationSeconds: int
    reason: str


class PublicDowntimeResponse(BaseModel):
    """The public availability report for the last `windowDays` local calendar days.

    Events are full recorded incidents, not clipped to the window: an incident that began
    before the first local day and continued into it is still returned, and the client
    clips it when drawing each day. `windowStart` and `windowEnd` are UTC instants; the
    days themselves are interpreted in `timeZone`.
    """

    windowDays: int
    timeZone: str
    windowStart: str
    windowEnd: str
    generatedAt: str
    events: list[PublicDowntimeEvent] = []


class TrafficDay(BaseModel):
    """One local calendar day of traffic, oldest first in the daily list."""

    date: str  # ISO date (YYYY-MM-DD) in the requested time zone
    visits: int
    uniqueVisitors: int
    logins: int


class TrafficStats(BaseModel):
    """Page views and successful logins, total and over the last 14 local days."""

    timeZone: str
    totalVisits: int
    totalLogins: int
    visitsToday: int
    uniqueVisitorsToday: int
    loginsToday: int
    daily: list[TrafficDay] = []


class AdminDashboardStatsResponse(BaseModel):
    totalDelegates: int
    committeeCounts: list[CommitteeCount] = []
    storage: StorageUsage
    downtimeEvents: list[DowntimeEvent] = []
    traffic: TrafficStats


# --- Admin: hash management & award reporting ---
# Shapes for the routes ported from the legacy CLI app (administrator.py). The CLI
# returned ad-hoc dicts (some with tuple values); on the platform they are modelled
# explicitly so /docs publishes them and the dashboard can render them directly.


class HashEntry(BaseModel):
    """One delegate account and its login hash."""

    name: str  # display key, e.g. "Lincoln High - #1" or "France (DISEC)"
    hash: str


class HashListResponse(BaseModel):
    hashes: list[HashEntry] = []


class AwardEntry(BaseModel):
    country: str
    award: str


class CommitteeAwards(BaseModel):
    committee: str
    awards: list[AwardEntry] = []


class AwardsOverviewResponse(BaseModel):
    committees: list[CommitteeAwards] = []


# --- Admin: announcements & conference links ---


class BroadcastEntry(BaseModel):
    """One announcement or conference link, as the admin editor sees it.

    `committee_name` is null when the line is addressed to every delegate. `starts_at`
    null means it is live already; `ends_at` null means it has no planned end.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str  # 'announcement' | 'link'
    body: str
    url: str | None = None
    committee_name: str | None = None
    position: int
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    created_at: datetime
    updated_at: datetime | None = None


class BroadcastListResponse(BaseModel):
    broadcasts: list[BroadcastEntry] = []


# --- Full-screen announcements ----------------------------------------------------------


class AnnouncementImageView(BaseModel):
    id: int
    alt: str


class AnnouncementMessage(BaseModel):
    id: int
    revision: int
    bodyMarkdown: str
    image: AnnouncementImageView | None = None
    acknowledged: bool


class AnnouncementAdminMessage(BaseModel):
    id: int
    revision: int
    bodyMarkdown: str
    image: AnnouncementImageView | None = None
    roles: list[str]
    updatedAt: datetime


class AnnouncementCurrentResponse(BaseModel):
    messages: dict[str, AnnouncementMessage | None]


class AdminAnnouncementCurrentResponse(BaseModel):
    messages: dict[str, AnnouncementAdminMessage | None]
    announcements: list[AnnouncementAdminMessage] = []


class AnnouncementImageUploadResponse(BaseModel):
    id: int


# --- Login-screen links ----------------------------------------------------------------


class LoginLinkEntry(BaseModel):
    """One button in the blue strip at the top of the login screen."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    label: str
    url: str
    position: int


class LoginLinkListResponse(BaseModel):
    links: list[LoginLinkEntry] = []


# --- Admin: conference checklist ---


class ConferenceChecklistItem(BaseModel):
    """A checklist line as the labels editor sees it: no tick, because that is per school."""

    id: int
    label: str


class ConferenceChecklistResponse(BaseModel):
    items: list[ConferenceChecklistItem] = []


class SchoolChecklistItem(BaseModel):
    """A checklist line joined with one school's tick."""

    id: int
    label: str
    completed: bool = False


class BulkChecklistProgressResponse(BaseModel):
    """How many schools one bulk tick reached. The caller re-reads the progress itself."""

    schools: int
    lines: int


class SchoolChecklistResponse(BaseModel):
    """One school's checklist state. `school_name` is included so a script can confirm it
    addressed the school it meant to."""

    school_id: int
    school_name: str
    items: list[SchoolChecklistItem] = []


class SchoolEntry(BaseModel):
    """One school, for the progress picker and the school/advisor hash tooling.

    `advisor_hash` is the access code the advisor signs up with. Admin-only, so it is
    returned unmasked - the same way /admin/hashes returns the delegates' real hashes.
    """

    id: int  # schools.account_id, which is the advisor's account id
    name: str
    advisor_hash: str | None = None


class SchoolListResponse(BaseModel):
    schools: list[SchoolEntry] = []


class SchoolDetails(BaseModel):
    """Every editable column of one school (the row minus the advisor foreign key)."""

    school_name: str
    school_address: str
    city: str
    state: str
    zip_code: str
    advisor_name: str
    advisor_phone: str
    advisor_email: str
    head_delegate_name: str
    head_delegate_email: str
    head_delegate_phone: str
    payment_status: str
    invoiceURL: str | None = None


class SchoolDelegateEntry(BaseModel):
    """One delegate of a school, as the Existing Schools view shows it.

    `has_paper` is about the *file*, not the row: a paper row whose bytes went missing is
    exactly what an admin rebuilding a school needs to see.
    """

    account_id: int
    name: str  # accounts.name, e.g. "Lincoln High - #1"
    country: str
    committee: str
    hash: str
    paper_status: str  # 'unsubmitted' | 'submitted' | 'graded'
    paper_grade: str | None = None
    has_paper: bool = False


class SchoolDetailResponse(BaseModel):
    """One school and its delegates, for the per-school detail view."""

    id: int
    advisor_hash: str | None = None
    school: SchoolDetails
    delegates: list[SchoolDelegateEntry] = []


class CommitteeChairEntry(BaseModel):
    """One chair of a committee, with the login hash the admin has to hand over."""

    account_id: int
    name: str
    email: str
    hash: str


class CommitteeDelegateEntry(BaseModel):
    """One delegate in a committee. `school_name` matters because a committee spans schools."""

    account_id: int
    name: str  # accounts.name, e.g. "Lincoln High - #1"
    country: str
    school_name: str
    hash: str
    paper_status: str
    paper_grade: str | None = None
    has_paper: bool = False


class CommitteeDetailResponse(BaseModel):
    """One committee: what it is, who chairs it, and who is in it."""

    committee_name: str
    committee_type: str | None = None
    topic: str | None = None
    double_delegation: bool = False
    chairs: list[CommitteeChairEntry] = []
    delegates: list[CommitteeDelegateEntry] = []


class DelegateRemovedResponse(BaseModel):
    """What removing one delegate from a committee actually removed."""

    delegate: str
    committee: str
    school: str
    files_deleted: int  # papers whose removal was attempted
    files_failed: int = 0  # papers that could not be unlinked; they are now orphans


class SchoolDeletedResponse(BaseModel):
    """What a school deletion actually removed."""

    school: str
    delegates_deleted: int
    files_deleted: int


# --- Admin: conference timeline ---


class TimelineEntry(BaseModel):
    """One timeline event as the admin editor sees it."""

    id: int
    phase: str  # 'preConference' | 'duringConference'
    label: str
    starts_at: datetime  # naive UTC, as stored
    # The conference's start line: re-datable, but not removable or renamable (§8.9).
    pinned: bool = False


class ConferenceStartResponse(BaseModel):
    """The conference's start time, for the header countdown.

    `starts_at` is an ISO-8601 instant with `+00:00`, so a browser parses it as UTC rather
    than as local time - the stored column is naive UTC. Null when the pinned event is
    missing, which lets the header hide the countdown instead of inventing a date.
    """

    label: str
    starts_at: str | None = None


class TimelineListResponse(BaseModel):
    events: list[TimelineEntry] = []


class DisplaysOverviewResponse(BaseModel):
    """The read-only snapshot the Admin -> Displays tab needs.

    `schoolChecklists` is one entry per school, sorted by school name; the tab's school
    picker and summary derive their `{id, name}` rows from it instead of calling
    GET /admin/schools. The advisor hash is intentionally absent: Displays only needs names,
    while Schools Management still reads the full school list.
    """

    broadcasts: list[BroadcastEntry] = []
    loginLinks: list[LoginLinkEntry] = []
    committees: list[str] = []
    checklist: ConferenceChecklistResponse = ConferenceChecklistResponse()
    schoolChecklists: list[SchoolChecklistResponse] = []
    timeline: TimelineListResponse = TimelineListResponse()


# --- Waivers ---------------------------------------------------------------------------


class WaiverQuestion(BaseModel):
    id: str
    label: str
    type: str  # 'short' | 'long'
    required: bool


class WaiverSignatureSlot(BaseModel):
    id: str
    label: str


class WaiverSignatureValue(BaseModel):
    id: str
    label: str
    name: str


class WaiverVersion(BaseModel):
    """One snapshot of a form, for the admin's version switcher and the signed view.

    A version is created by any change to what a signer reads - title, description,
    agreement wording, audience or questions - so the text here is exactly what somebody
    who signed this version agreed to."""

    version: int
    label: str
    savedAt: str
    title: str = ""
    description: str = ""
    agreement: str = ""
    signatures: list[WaiverSignatureSlot] = []
    questions: list[WaiverQuestion] = []
    isCurrent: bool = False


class WaiverListItem(BaseModel):
    """A form on the signer's Waivers tab. Never carries answers."""

    id: int
    title: str
    description: str
    status: str  # 'pending' | 'signed'
    signedAt: str | None = None
    amendedAt: str | None = None
    dueAt: str | None = None  # 'YYYY-MM-DD'
    overdue: bool = False
    questionCount: int
    requiredCount: int


class WaiverFormView(BaseModel):
    """The form as a signer fills it."""

    id: int
    title: str
    description: str
    agreement: str = ""  # shown above the signature
    signatures: list[WaiverSignatureSlot] = []
    version: int
    dueAt: str | None = None
    overdue: bool = False
    questions: list[WaiverQuestion] = []
    versions: list[WaiverVersion] = []


class WaiverSignatureView(BaseModel):
    id: int
    formId: int
    signatureName: str
    signatures: list[WaiverSignatureValue] = []
    signedAt: str
    amendedAt: str | None = None
    formVersion: int
    answers: dict[str, str] = {}
    amendments: list[dict] = []


class WaiverSignResponse(BaseModel):
    resubmitted: bool
    signedAt: str
    amendedAt: str | None = None


class WaiverFormSummary(BaseModel):
    id: int
    title: str
    audience: str
    dueAt: str | None = None
    active: bool
    version: int
    questionCount: int
    signatureCount: int
    signatures: list[WaiverSignatureSlot] = []
    overdue: bool = False


class WaiverFormDetail(WaiverFormSummary):
    description: str
    agreement: str = ""
    questions: list[WaiverQuestion] = []
    versions: list[WaiverVersion] = []
    signedVersions: dict[str, int] = {}


class WaiverSignatureRow(BaseModel):
    """One row of the admin's validity list, sorted by school."""

    id: int
    formId: int
    formTitle: str
    school: str
    role: str
    person: str
    signatureName: str
    signatures: list[WaiverSignatureValue] = []
    signedAt: str
    amendedAt: str | None = None
    formVersion: int
    dueAt: str | None = None
    overdue: bool = False


class WaiverSignatureDetail(BaseModel):
    signature: WaiverSignatureView
    form: WaiverFormSummary
    versions: list[WaiverVersion] = []


# --- Event Program ---------------------------------------------------------------------


class ProgramImage(BaseModel):
    """One uploaded image as the page and editor see it.

    `id` is what the editor sends back on save and uses to delete a fresh upload; `url` is
    derived from the id by the API and is what both clients display.
    """

    id: int
    url: str
    alt: str = ""


class ProgramMember(BaseModel):
    """One entry in a Directors or Special Thanks list."""

    name: str = ""
    role: str = ""


class ProgramTextSection(BaseModel):
    """One text box, with its optional member list and top/bottom images."""

    title: str = ""
    body: str = ""
    members: list[ProgramMember] = []
    topImage: ProgramImage | None = None
    bottomImage: ProgramImage | None = None


class ProgramScheduleItem(BaseModel):
    time: str = ""
    title: str = ""
    location: str = ""


class ProgramScheduleDay(BaseModel):
    title: str = ""
    date: str = ""
    topImage: ProgramImage | None = None
    bottomImage: ProgramImage | None = None
    items: list[ProgramScheduleItem] = []


class ProgramCommittee(BaseModel):
    name: str = ""
    image: ProgramImage | None = None
    pingUrl: str = ""


class ProgramCommitteeMap(BaseModel):
    title: str = ""
    placeholder: str = ""
    committees: list[ProgramCommittee] = []


class ProgramRestaurantItem(BaseModel):
    name: str = ""
    description: str = ""
    pingUrl: str = ""


class ProgramRestaurants(BaseModel):
    title: str = ""
    items: list[ProgramRestaurantItem] = []


class ProgramResponse(BaseModel):
    """The whole Event Program as consumed by the public page and the admin editor."""

    released: bool = True
    conferenceName: str = ""
    letter: ProgramTextSection
    specialThanks: ProgramTextSection
    directors: ProgramTextSection
    schedule: list[ProgramScheduleDay] = []
    committeeMap: ProgramCommitteeMap
    guestSpeaker: ProgramTextSection
    fundraiser: ProgramTextSection
    importantNotes: ProgramTextSection
    restaurants: ProgramRestaurants


class ProgramNotReleasedResponse(BaseModel):
    """The public read while Admin -> Event Program has "Display program" switched off."""

    released: bool = False
    message: str = "Program not released yet"


class ProgramReleaseResponse(BaseModel):
    """The current state after flipping the Event Program's display switch."""

    released: bool


class ProgramImageDeleteResponse(BaseModel):
    deleted: bool
