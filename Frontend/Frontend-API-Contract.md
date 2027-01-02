# Frontend → Backend API Contract

The JSON (and file-blob) responses the frontend expects from the backend, derived from the
Vue views in `Frontend/src/views/`. Every view that calls the API is covered below.

---

## Global Conventions

### Base URL

`Frontend/src/api/client.js`:

```js
baseURL: import.meta.env.VITE_API_BASE_URL || '/api'
```

Every relative path in this document resolves against that base. `GET /auth/login` therefore
becomes `GET /api/auth/login` by default.

### Authentication

- Every request is sent with `Authorization: Bearer <token>`, populated automatically from
  `stores/auth`.
- The token is the one returned by `/auth/login` or `/auth/register`.

### Response shape

Data fields are returned at the **top level** of the response body. Views read
`response.data.<field>` or `response.data.<collection>` directly; responses are not wrapped.

### Error shape

Error responses are sent as:

```json
{ "message": "Human-readable error string" }
```

The client interceptor reads `error.response.data.message` and displays it as a toast; if it
is absent, a generic `"Server Error (<status>)"` message is shown instead. A `401` also
clears the auth session and redirects to the login page.

### Field validation (`422`)

Request bodies are validated against the same length limits as the database columns, so an
over-long value is rejected before it reaches Postgres (which would answer with a `500`). The
body is the usual `{"message": ...}`, written as a sentence because it goes straight into the
toast:

```json
{ "message": "Advisor phone must be at most 20 characters." }
```

- Up to three problems are reported at once, joined by `; `:
  `"School address must be at most 200 characters; zip code must be at most 10 characters."`
- A missing field reads `"Advisor name is required."`; a nested entry names its row:
  `"FinalAssignments (entry 1) must be at most 100 characters."`
- Limits come from `crud/database_schema.py` — see `schemas/request_models.py` for the
  mapping. Storage limits live in the models; business rules that need their own wording
  (blank or duplicate checklist labels, an unsupported `payment_status`, a delegate triple
  that is not three items) stay in the endpoints and still return `400`.

### File responses

Endpoints documented as **blob** return raw binary or text (`responseType: 'blob'`), not JSON.
PDF endpoints are consumed as `application/pdf`; the admin log/export endpoints are consumed
as `.txt` and `.csv` respectively.

---

## 1. Auth — `LoginRegisterView.vue`

Both routes are **pre-auth** and can require a Cloudflare Turnstile token, sent in the
`X-Turnstile-Token` header (not the JSON body, so the body contract stays as below).

- Required only when the server has `TURNSTILE_SECRET` set. Without it the header is ignored,
  which is how development and the test suite run; the API writes `captcha.disabled` to the
  technical log at startup so a production deploy cannot miss it.
- Three things are checked server-side, not just `success`: the **action** must be `auth`
  (the widget's configured action), the token must not be older than 5 minutes or reused, and
  the **hostname** Siteverify reports must be in the server's `TURNSTILE_HOSTNAMES` allow-list.
  An empty allow-list rejects everything rather than accepting any hostname.
- A missing, expired (>5 min), reused or forged token → `400` with
  `{"message": "Please complete the human check and try again."}`. The view shows that in a
  toast and resets the widget, because Turnstile tokens are single-use.
- Cloudflare unreachable → `503` `"The human check is unavailable right now. Please try again
  in a moment."` Fail-closed, but the visitor is told it is not their fault.
- The site key is `VITE_TURNSTILE_SITE_KEY`, baked in at build time: a production build must
  be made with it set, or the widget is compiled out while the server still demands a token.
  The two keys are a pair — set both or neither.

### 1.1 `POST /auth/login`

Request:

```json
{ "hash": "string", "password": "string" }
```

Response `200`:

```json
{
  "user": {
    "name": "string",
    "role": "delegate | advisor | chair | admin"
  },
  "token": "string"
}
```

Field notes:
- `user.name` is used in the welcome toast (falls back to `"User"`).
- `user.role` determines the post-login redirect: `/{role}/dashboard`.

#### Admin CLI / integration login

A trusted CLI or application cannot solve the Turnstile widget, so it may present the
server's `ADMIN_API_KEY` as its bearer token and send **no body** and no
`X-Turnstile-Token`:

```bash
curl -sS -X POST "$BASE/api/auth/login" \
  -H "Authorization: Bearer $ADMIN_API_KEY"
```

Response: the normal `{user, token}` shape, for the first account whose role is `admin`.
The token is an ordinary 3-day session, so every later call uses
`Authorization: Bearer <token>` as usual. When `ADMIN_API_KEY` is unset (development, the
test suite) this path does not exist and the request is answered as anonymous. A wrong
key is not special-cased: it is treated as no key at all, so the human check still
applies.

The key is server-side configuration, never a browser value. Generate one with
`python -c "import secrets; print(secrets.token_urlsafe(32))"` and keep it out of the repo.

### 1.2 `POST /auth/register`

Request: identical to login (`{ hash, password }`).

Response `200`: identical to login (`{ user, token }`).

### 1.3 `POST /auth/logout`

Revokes the session behind the `Authorization: Bearer` token. No body.

Response `204`, always — including with no token, an unknown token, or a token that has
already been logged out. Logout is idempotent by design: the client has signed the user out
locally either way, and a `401` here would only put an error toast on top of a successful
sign-out.

- Removes **only the presented session**, so a second device stays signed in. Reissuing a
  hash still revokes every session for that account.
- The view calls it best-effort before clearing local state; a network failure does not
  stop the sign-out.
- `authStore` persists `token`/`user` in `localStorage` on login and clears them on logout,
  so a refresh keeps the session and signing out leaves nothing behind.

---

## 2. Delegate — `DelegateDashboardView.vue`

### 2.1 `GET /delegate/my-assignment`

```json
{
  "announcements": ["string"],
  "delegate": {
    "committee": "string",
    "country": "string",
    "committeeTopic": "string",
    "chairs": ["string"]
  },
  "conferenceLinks": [
    { "text": "string", "url": "string" }
  ],
  "positionPaper": {
    "status": "unsubmitted | submitted | graded",
    "score": "string | number",
    "feedback": "string",
    "instructions": ["string"],
    "criteria": [
      { "id": "string | number", "label": "string", "score": 8, "maxScore": 10 }
    ]
  }
}
```

Field notes:
- `announcements` is rendered as one line each in the bar at the top of the page, in the
  order sent, and the bar is hidden when the list is empty. The backend caps this at 3
  (2 general + 1 for the delegate's own committee), sending general lines first, so the
  bar can never overflow.
- `conferenceLinks` is padded/trimmed client-side to exactly 5 slots; surplus entries are
  ignored. The backend caps the total at 5 (2 general + 3 for the delegate's committee),
  so nothing is normally dropped.
- `instructions` renders as an ordered list.
- `delegate.committee` and `delegate.country` fall back to `"Unassigned"` when empty.
- `delegate.committeeTopic` is the committee's topic as the admin wrote it, printed
  unlabelled under the committee name. Empty (or absent) hides the line.
- `delegate.chairs` is the committee's chair names, sorted. The panel joins them with
  commas and renders **"Undecided"** when the list is empty, because a committee can exist
  before anyone has been assigned to chair it.
- `score`, `feedback`, and `criteria` populate the **Grade & Chair Feedback** panel and are
  only displayed when `positionPaper.status` is `"graded"`. While the paper is `"submitted"`
  or `"unsubmitted"` the panel shows a waiting message instead.
- `criteria` supplies the per-criterion breakdown: each row renders `label`, `score`,
  `maxScore`, and a bar showing `score / maxScore`. Leave it empty until the paper is graded.
  The backend must join the chair's stored `scores` map (see §6.3) against the grading rubric
  (see §6.1) to resolve `label` and `maxScore` — a delegate cannot read `/chair/rubric`.
- `feedback` is the chair's written comment (see §6.3); when graded without a comment it
  falls back to "No comments were provided."
- `score` is rendered verbatim as the final score, so send it pre-formatted (e.g. `"18/20"`).

### 2.2 `POST /delegate/upload-paper`

Request: `multipart/form-data` with a single field named **`paper`** (PDF).

Response: body is not read; only the status code matters.

Field notes:
- Re-uploading is allowed until a chair has graded the paper (`409` after that); each upload is
  its own row, and the newest one is what everything downstream serves.
- **Storage is bounded to one file per delegate.** The previous file is deleted once the new
  one is committed — the rows stay as history, but only the live paper's bytes exist. The
  sweep runs after the commit and keeps *the newest row's* file, so two overlapping uploads
  cannot leave two files behind: whichever request finishes last removes the other's.
- **At most `MAX_UPLOADS_PER_HOUR` (5) uploads per delegate in a rolling hour**, then `429` with
  a `Retry-After` header. That is per *account*, independent of Caddy's per-IP limits.
- Rejections: `400` if the file is not a PDF (checked by the `%PDF-` signature, not just the
  name), `413` if it exceeds `PAPER_MAX_MB`, `404` if the account has no delegate profile,
  `429` for the hourly cap. Caddy also answers `429` with the same `{"message": ...}` shape
  when the per-IP rate is exceeded before the request reaches the app.
- Dropping a delegate through the admin hash tooling deletes its stored paper as well.

### 2.3 `GET /delegate/my-paper`

Response: **blob** — the caller's own position paper as a PDF, saved by the view as
`<country>_Position_Paper.pdf`.

Field notes:
- Scoped by the token: there is no delegate id in the path, so a delegate can only ever fetch
  their own paper.
- The newest upload is served, matching the `positionPaper.status` reported by §2.1.
- `404` with a message distinguishing "nothing submitted yet" from "the stored file is missing".
  The view only shows the button once something has been submitted, but a file deleted from the
  storage volume behind the API's back still lands here.

---

## 3. Advisor — `AdvisorDelegatesView.vue`

### 3.1 `GET /advisor/delegates`

```json
{
  "delegates": [
    {
      "id": 1,
      "country": "string",
      "committee": "string",
      "paperStatus": "unsubmitted | submitted | graded",
      "paperGrade": "string | null",
      "hash": "string",
      "registered": true,
      "doubleDelegation": false,
      "waivers": { "signed": 2, "total": 3 }
    }
  ],
  "total": 12
}
```

Field notes:
- `total` is shown in the stats bar; `delegates` drives the list. It counts **people**, not
  sign-ins: a row whose committee is double delegation is two delegates, so it adds 2.
- `hash` is masked as `••••••••` until hashes are revealed via §3.3.
- `doubleDelegation` is `true` when the delegate's committee has the double-delegation setting
  (§8.10). The view marks the row `×2`; the row is still one sign-in and one hash, because the
  pair shares it.
- `paperStatus` must be one of the three literals: it selects the badge style and disables the
  download button when `"unsubmitted"`.
- `paperGrade` displays as `"N/A"` when falsy.

### 3.2 `GET /advisor/delegates/{delegateId}/paper`

Response: **blob** — PDF, saved as `delegate_<id>_paper.pdf`.

### 3.3 `POST /advisor/verify-hashes`

Request:

```json
{ "password": "string" }
```

Response `200`:

```json
{ "delegates": [ /* delegate objects as in §3.1, with real `hash` values */ ] }
```

Field notes:
- On failure, the 4xx body's `message` is shown inside the password modal, falling back to
  `"Incorrect password. Access denied."`.

---

## 4. Advisor — `AdvisorSchoolView.vue`

### 4.1 `GET /advisor/school`

```json
{
  "school": {
    "name": "string",
    "address": "string",
    "city": "string",
    "state": "string",
    "zip": "string",
    "advisorName": "string",
    "advisorEmail": "string",
    "advisorPhone": "string",
    "headDelegateName": "string",
    "headDelegateEmail": "string",
    "headDelegatePhone": "string"
  },
  "billing": {
    "invoiceUrl": "string",
    "paymentStatus": "paid | partially paid | unpaid"
  },
  "checklist": [
    { "label": "string", "completed": true }
  ]
}
```

Field notes:
- Empty string values render as `"N/A"` in the school panels.
- `billing.paymentStatus` is matched case-insensitively; `paid`, `partially paid`, and `unpaid`
  (default) each have a distinct badge style.
- `billing.invoiceUrl` renders as a link when present, otherwise "No invoice available".
- `checklist[].completed` toggles the check indicator on each row.
- `checklist` labels are conference-wide, but `completed` is **this school's own tick**
  (`checklist_progress`, §8.7) — another school ticking a line does not affect this one.
  Before an admin fills the labels in it returns `[]`, which renders the panel empty.

---

## 5. Chair — `ChairCommitteeView.vue`

### 5.1 `GET /chair/committee/overview`

```json
{
  "chairName": "string",
  "committeeName": "string",
  "committeeType": "General Assembly | Crisis | ...",
  "topic": "string",
  "doubleDelegation": false,
  "delegatesRegistered": 10,
  "totalDelegates": 15,
  "papersGraded": 4,
  "totalPapersSubmitted": 7,
  "timeline": {
    "preConference": [
      { "label": "string", "timestamp": "ISO-8601 date string" }
    ],
    "duringConference": [
      { "label": "string", "timestamp": "ISO-8601 date string" }
    ]
  }
}
```

Field notes:
- `committeeType` and `topic` come from the committee row, not from the chair profile. Both
  columns are optional on that row, so they arrive as `""` when the admin has not filled them
  in; the panel prints "Not set" in that case. `topic` is a sentence, so the view renders it
  as a wrapping full-width row rather than beside a label.
- `timeline` must always contain both keys, even when empty; the template iterates both directly.
- `timestamp` must be a parseable date string. It is compared against the current time to derive
  each event's upcoming/completed status (checkpoints have no "in progress" state), and is
  formatted for display.
- Each `timestamp` carries an explicit UTC offset (`2026-10-10T16:00:00+00:00`). The database
  stores naive UTC, but `new Date("2026-10-10T16:00:00")` in a browser would read that as *local*
  time and shift every event by the viewer's offset — so the offset is part of the contract, not
  decoration. Both lists arrive sorted by time ascending, because the view uses the next event's
  time as the end of the current window.
- Counts render as `delegatesRegistered / totalDelegates` and `papersGraded / totalPapersSubmitted`.
- `doubleDelegation` mirrors the committee's setting (§8.10). It is `true` when every
  delegation in the committee is a pair sharing one sign-in. `delegatesRegistered` and
  `totalDelegates` are **counts of people** and are already doubled in that case; the paper
  counters are not, because a pair submits one paper. The view shows a note explaining the
  doubled delegate counts.

---

## 6. Chair — `ChairGradingView.vue`

### 6.1 `GET /chair/rubric`

```json
[
  { "id": "string | number", "label": "string", "maxScore": 10 }
]
```

Field notes:
- `id` is the list key and the key used in the `scores` map.
- `maxScore` values are summed to compute the maximum possible total.
- This is the grading rubric. The awards rubric at `/chair/awards/rubric` (§7.2) has a
  different shape.
- Conference-wide and **admin-editable** (§8.11), so this reads the saved document rather
  than a constant in the code. An empty array means no rubric has been configured and
  grading is refused with `400`.

### 6.2 `GET /chair/delegates`

```json
[
  {
    "id": 1,
    "country": "string",
    "committee": "string",
    "status": "unsubmitted | submitted | graded",
    "submissionDate": "2026-10-04T19:00:00+00:00",
    "totalScore": "string",
    "scores": { "<rubricId>": 8 },
    "comments": "string",
    "assignedAward": "None | Candidate | Verbal Commendation | Honorable Mention | Outstanding Delegate | Best Delegate | Best Research"
  }
]
```

Field notes:
- Top-level array; scoped to the chair's own committee, ordered by country.
- `status` gates the View & Grade and PDF buttons (`"unsubmitted"` disables both).
- `scores` keys correspond to rubric `id` values; a stored mark that is not a number is dropped.
- `totalScore` is a display string (e.g. `"18/20"`), empty until the paper is graded.
- `assignedAward` is the award already decided on the awards view, rendered as a line under the
  delegate's country so the paper is graded in context. Decided in §7.4, not here.
- `submissionDate` is the newest upload's time as an ISO-8601 instant **with a UTC offset**, so
  the view can localise it — the column is naive UTC, and `new Date("…")` without an offset would
  read it as the viewer's local time. Empty for a delegate who has never uploaded.
- **There is no `pdfUrl`.** An `<iframe src>` does not send the Authorization header, so the view
  fetches §6.4 as a blob through the API client and previews the resulting object URL. Signing a
  URL instead would have made each paper reachable by a link that outlives the session.

### 6.3 `POST /chair/papers/{delegateId}/grade`

Request:

```json
{
  "delegateId": 1,
  "scores": { "<rubricId>": 8 },
  "totalScore": "18/20",
  "comments": "string"
}
```

Field notes:
- `totalScore` is a **string** in `"<earned>/<max>"` form, but the server **recomputes** it as
  `<sum of scores>/<sum of rubric maxima>` and stores that; the submitted value is ignored, so a
  client cannot record a score line that disagrees with the rubric. The denominator is always the
  whole rubric, so an unscored criterion counts as zero rather than shrinking the maximum.
- `delegateId` in the body is ignored — the path segment is authoritative.
- `scores` keys must be criteria from §6.1, and each mark must be between `0` and that
  criterion's `maxScore` (`400` otherwise; the input's `max` attribute is only a hint).
- `comments` are capped at 500 characters; a blank comment stores `null`, so §2.1's
  "No comments were provided." fallback applies.
- Grading sets `paper_status` to `"graded"`, which is what then makes §2.2 refuse a replacement
  upload. Re-grading is allowed and overwrites the previous marks — a chair correcting a mistake.
- Grading a delegate who has not submitted returns `409`; a delegate outside the chair's committee,
  or a chair profile that does not exist, returns `404`. `400` also if the grading rubric has no
  criteria configured, because grading against nothing would store a meaningless `"0/0"`.

Response: body is not read.

### 6.4 `GET /chair/papers/{delegateId}/download`

Response: **blob** — PDF, saved as `<country>_Position_Paper.pdf`.

---

## 7. Chair — `ChairAwardsView.vue`

### 7.1 `GET /chair/awards/options`

```json
["Verbal Commendation", "Honorable Mention", "Outstanding Delegate", "Best Delegate", "Best Research"]
```

Field notes:
- Top-level array of strings.
- `"None"` and `"Candidate"` are built into the template and must not be included here.

### 7.2 `GET /chair/awards/rubric`

```json
[
  {
    "id": "string | number",
    "label": "string",
    "levels": [
      { "score": 4, "label": "string", "description": "string" }
    ]
  }
]
```

Field notes:
- `levels[].score` is both the list key and the value stored in `scores`.
- Each criterion's maximum is derived client-side as the highest `level.score`.
- One score per criterion is stored, selected by clicking a level cell.
- Conference-wide and **admin-editable** (§8.11). A criterion's levels keep the order they
  were saved in, which is the order the matrix renders.

### 7.3 `GET /chair/awards/delegates`

```json
[
  {
    "id": 1,
    "country": "string",
    "committee": "string",
    "assignedAward": "Candidate | Verbal Commendation | Honorable Mention | Outstanding Delegate | Best Delegate | Best Research | None",
    "scores": { "<criterionId>": 4 },
    "totalScore": 12,
    "paperStatus": "unsubmitted | submitted | graded",
    "paperScore": "18/20"
  }
]
```

Field notes:
- `assignedAward` drives both the summary counters and the card colour class; it must match one
  of the listed values.
- `totalScore` renders as `"<n> pts"` and is hidden when `null`. It is `null` until a chair has
  saved something for that delegate, and it is the sum of `scores` — stored as a float, so a
  fractional level score (2.5) is not rounded.
- `scores` is the stored `{criterionId: mark}` map; a stored entry that is not a number is
  dropped rather than failing the roster.
- `paperStatus` / `paperScore` are the position paper behind the decision, shown at the top of
  the rubric view. `paperScore` is the display string (e.g. `"18/20"`) and is empty until the
  paper is graded. `paperStatus` also tells the view whether an official award is possible:
  `"unsubmitted"` means it is not (§7.4).

### 7.4 `POST /chair/awards/{delegateId}`

Request:

```json
{
  "delegateId": 1,
  "assignedAward": "Honorable Mention",
  "scores": { "<criterionId>": 4 },
  "totalScore": 12
}
```

Field notes:
- `totalScore` is a **number** here, but the server **recomputes** it as the sum of `scores` and
  stores that — the total is derived, and a client that disagreed would put a wrong number in
  front of the chair. `delegateId` in the body is likewise ignored; the path segment wins.
- The frontend requires every rubric criterion to be scored before an official award
  (anything other than `"None"` or `"Candidate"`) can be assigned, and the API enforces the same
  rule: an incomplete set returns `400` naming the missing criteria, so a script cannot store an
  award that was never evaluated.
- `scores` keys must be criteria from §7.2 — an unknown id returns `400` rather than being
  parked in the database.
- `assignedAward` must be one of §7.1's names plus `"None"` and `"Candidate"`; anything else
  returns `400`.
- An **official award** (anything other than `"None"` or `"Candidate"`) requires the delegate to
  have submitted a position paper: with `paperStatus: "unsubmitted"` the request returns `409`
  (`{"message": "This delegate has not submitted a position paper yet."}`) and nothing is stored.
  `"None"` stays allowed so an award can always be cleared, and `"Candidate"` is a shortlist
  marker rather than an award.
- Deleting a delegate from the chair's committee scope answers `404`. Saving `"None"` with no
  marks clears the stored scores and resets `totalScore` to `null`.

Response: body is not read.

---

## 8. Admin — `AdminDashboardView.vue`

### 8.1 `GET /admin/dashboard-stats?tz=UTC`

```json
{
  "totalDelegates": 128,
  "committeeCounts": [
    { "committee": "DISEC", "count": 42, "doubleDelegation": false }
  ],
  "storage": {
    "usedGb": 12.4,
    "totalGb": 100
  },
  "downtimeEvents": [
    {
      "id": 1,
      "startTime": "string",
      "endTime": "string",
      "duration": "string",
      "reason": "string",
      "startIso": "2027-01-01T21:25:00+00:00",
      "endIso": "2027-01-01T21:30:00+00:00",
      "durationSeconds": 300
    }
  ],
  "traffic": {
    "timeZone": "UTC",
    "totalVisits": 120,
    "totalLogins": 34,
    "visitsToday": 18,
    "uniqueVisitorsToday": 9,
    "loginsToday": 4,
    "daily": [
      { "date": "2026-12-09", "visits": 7, "uniqueVisitors": 6, "logins": 2 }
    ]
  }
}
```

Field notes:
- `committeeCounts[].committee` is the list key and the displayed committee name.
- `totalDelegates` and `committeeCounts[].count` count **people**, not sign-ins. A committee
  with double delegation (§8.10) stores one row per pair sharing a sign-in, so its count is
  doubled; `doubleDelegation` says which rows were doubled and the view marks them.
- `storage` is the filesystem the API runs on (`STORAGE_PATH`, default `/`), as used/total
  GiB rounded to one decimal — the same numbers `df -h` shows, so they can be compared with a
  terminal. An unreadable path reports `0`/`0`, which renders the bar at `0%`, rather than
  failing the whole dashboard.
- `startTime`, `endTime`, and `duration` are pre-formatted display strings: `"Oct 13, 05:59 UTC"`
  and `"12m 30s"` / `"1h 1m"` / `"2d 7h"`. UTC is stated explicitly because the server does not
  know the browser's timezone and these are read by whoever is on call.
- `startIso`, `endIso`, and `durationSeconds` are the canonical machine-readable values for the
  same incident. They are also what the public Site Status feed returns, and they let the view
  group incidents into complete local calendar days without parsing the display strings.
- `downtimeEvents` covers the last **30 days**, newest first. The admin request leaves the
  window in UTC; the public endpoint accepts the viewer's timezone.
- An empty `downtimeEvents` array renders the "No downtime incidents" message. That is also what
  a fresh install shows before the monitor has any data.
- `tz` is the IANA time zone used for the `traffic` daily rows and "today"; it defaults to
  `UTC`. The admin's Diagnostics picker sends its selection. Aggregating in PostgreSQL is
  required because a day is not a fixed set of hours across daylight-saving changes; an
  unknown zone is a `400` with `{"message": "Unknown time zone."}`.
- `traffic.totalVisits` and `traffic.totalLogins` are all-time totals since the release that
  added the tracker. `daily` always has 14 rows, oldest first, zero-filled. Page views are
  counted by a browser beacon (`POST /telemetry/visit`); admin pages and obvious bots are
  ignored on both sides. Logins are successful `/auth/login` calls only - registration's
  automatic sign-in is not included. No historical backfill exists.

The beacon is unauthenticated and takes `{"visitorId": "...", "path": "/route"}`; it always
answers `204` so a filtered request reveals nothing. `visitorId` is a random browser value
stored in localStorage, and the database keeps only a salted hash scoped to the UTC day.

**Where downtime comes from.** There is no uptime service to ask, so a separate `monitor`
service keeps the evidence (see `core/monitor.py` and `compose.yaml`). Every 30 s it requests
`/healthz` over **both** the published HTTP and HTTPS ports. Caddy load-balances that path
across the API replicas, retries another replica when one fails or does not answer `200`,
and forwards the API's `/healthz`, which checks the database. A successful probe therefore
means Caddy, at least one API and the database answered through the public ports; it does
not require every replica to be healthy. A beat is written only when both targets answer;
an outage is inferred when the next successful beat arrives more than 60 s after the last.
Files under `LOG_DIR`:

| file | written | read by |
| --- | --- | --- |
| `heartbeat.log` | a timestamp on every successful cycle, trimmed to the last 5 lines | gap detection only |
| `downtime.log` | one line per detected outage, appended, never trimmed | this endpoint's 30-day report |
| `monitor.liveness` | the end of every probe cycle, successful or not | the monitor container healthcheck only |

Design points worth knowing when reading the dashboard:
- The threshold is **two intervals**, so one missed probe is not recorded; a longer failure is.
- The reason distinguishes the two cases: `"monitoring restarted"` when the gap was found by
  startup's first successful beat (the monitor itself was not running, so the site's state during
  that window is unknown), `"site unreachable"` when probes failed mid-run.
- An outage is **inferred**: nothing can report an outage while the host is down, so `endTime` is
  when the monitor came back, not necessarily when the site did.
- The HTTPS probe completes a TLS handshake but does not verify the certificate's trust or
  hostname (the monitor reaches the published port by loopback); certificate expiry remains the
  web container healthcheck's separate check.
- A gap over 30 days is treated as a clock jump (NTP step, restored snapshot) and ignored rather
  than recorded as a month-long outage.
- History is kept in `downtime.log` rather than derived from `heartbeat.log`, because the
  heartbeat file only holds a couple of minutes of beats.

### 8.2 File downloads

| Endpoint | Response |
| --- | --- |
| `GET /admin/logs/business.txt` | **blob** — plain text |
| `GET /admin/logs/technology.txt` | **blob** — plain text |
| `POST /admin/export/database.csv` | **blob** — CSV (`{"password": "..."}` required) |

Field notes:
- The log downloads are fetched with `responseType: 'blob'` and saved as
  `business-log.txt` and `technology-log.txt`.
- The database export is fetched the same way, but first sends the admin's password in the
  JSON body of a `POST`. It uses the same re-authentication pattern as
  `POST /advisor/verify-hashes`: a wrong password returns `403` with
  `{"message": "Incorrect password. Access denied."}` and streams no file. It is saved as
  `database-export.csv`. The file contains access codes, password hashes and session-token
  hashes; it is as sensitive as the database itself.
- Both logs are plain text, one event per line, appended to. They are **never** an error body: a
  log that has not been written yet downloads as an empty file, because the view saves whatever
  bytes come back and a JSON error would end up inside the downloaded `.txt`.
- A line reads `2026-10-14T05:26:52Z login.failed actor=chair:2 hash=CHAI…(6) reason=bad_password`
  — a UTC timestamp, an `action`, then `key=value` fields (values containing spaces are quoted).

**Which log gets what** (a convention, since nothing in the code can enforce it):

| `technology.txt` | `business.txt` |
| --- | --- |
| logins and their failures, registrations, hash issuing/reissuing/dropping, hash reveals, database setup | papers submitted and graded, awards assigned, announcements published/edited/withdrawn, checklist labels and per-school progress, timeline changes |

Conventions worth knowing:
- **No access code is ever written in full.** Login lines record a masked fragment
  (`AB12…(16)`) — enough to correlate a code with an account, not enough to use it. The
  technical log is still sensitive and is written mode `0600`.
- `actor` is `role:id`, so it survives a rename; `-` means no caller (a script).
- One action can legitimately appear in both logs when it is both a credential and a business
  event: dropping delegates revokes their codes (technical) *and* changes the roster (business).
- Location is `LOG_DIR`, defaulting to `Backend/logs`; on the server point it somewhere durable
  such as `/var/log/scvmun`, owned by the account that runs the API.

### 8.4 Delegate hashes

Moved here from the retired CLI app (`administrator.py`). They now live under the
admin router, so they require an admin session like the rest of §8.

#### 8.4.1 `POST /admin/hashes`

Request:

```json
{
  "school_name": "Lincoln High School",
  "finalAssignments": {
    "1": ["DISEC", "France"]
  }
}
```

Field notes:
- **Every committee named in `finalAssignments` must already exist** (§8.10). An unknown one
  returns `404` and creates nothing; committees are no longer conjured from a typo.
- `school_name` identifies the school the new delegates belong to. **This endpoint does not
  create the school** (it was named `create_school_or_delegate_hashes` before the split, and
  no school was ever created there): an unknown name returns `404` pointing at
  `POST /admin/schools`, which creates the school, its advisor account and the advisor's
  hash. Create first, then mint delegates.
- `finalAssignments` keys are the per-school labels the form uses as row positions
  ("1", "2", …); the backend turns each into the `<school> - #<key>` display name.
  Its value is positional — `[committee, country]`. The legacy CLI shape
  `[committee, committeeType, country]` is still accepted, but a committee's type belongs
  to the committee row (`committees.committee_type`), not to a delegate, so that middle
  item is ignored: `delegates` has no column for it.
- A `(committee, country)` pair that already has an account is rejected with `409`
  ("regenerate" is the intended way to reissue). Double-delegation partners share one
  account, so two rows naming the same committee and country mint **one** account and
  **one** hash; both rows are still echoed back, with the same `hash` value. Whether the
  committee as a whole is double delegation is its own setting (§8.10) and only affects how
  the delegate counts are reported.

Response `201`:

```json
{
  "hashes": [
    { "name": "Lincoln High School - #1", "hash": "hash123abc" }
  ]
}
```

Field notes:
- One entry per submitted delegate, in submission order. `name` is the label the backend
  built, and `hash` is the freshly minted login hash — the only time it is sent in
  clear text apart from `GET /admin/hashes`.

#### 8.4.2 `POST /admin/hashes/regenerate/delegate`

Request:

```json
{ "committee": "DISEC", "country": "France" }
```

Response `200`:

```json
{ "name": "France (DISEC)", "hash": "hash789ghi" }
```

The new hash replaces the login code, clears the delegate's password and revokes their
sessions. The old hash and old password both stop working; the delegate registers again with
the new hash through First-Time Register and chooses a new password. Reissue is the recovery
operation, not a separate reset.

#### 8.4.3 `GET /admin/hashes`

Query: `schoolName` (optional) — narrows the list to a single school.

Response `200`: `{ "hashes": [ { "name": "string", "hash": "string" } ] }`

### 8.5 `GET /admin/awards`

```json
{
  "committees": [
    {
      "committee": "DISEC",
      "awards": [
        { "country": "France", "award": "Best Delegate" }
      ]
    }
  ]
}
```

Field notes:
- Read-only, conference-wide report of assigned awards. The writable, chair-scoped award
  routes remain §7.4.
- `committees[].committee` is the list key; `awards[].country` is the per-row key.

### 8.6 Announcements & conference links

The lines delegates see on their dashboard (§2.1). An admin edits them from the
**Displays** tab, under *Delegates*. `kind` selects the strip: `announcement` feeds the bar at
the top of the delegate page, `link` feeds the five slots in the "Conference & General
Info" panel.

`committee_name` is `null` for a line addressed to every delegate, or a committee name to
reach only that committee. Timestamps are **naive UTC** (no timezone suffix); the admin UI
converts to and from the browser's local time. `starts_at` null means live immediately,
`ends_at` null means no planned end.

**Capacity** is enforced per target, counting lines that have not ended yet — an expired
line releases its place, a scheduled one already holds it, so the totals below are a hard
ceiling on what any delegate sees at once:

| kind | global (`committee_name: null`) | per committee | most a delegate can see |
| --- | --- | --- | --- |
| `announcement` | 2 | 1 | 3 |
| `link` | 2 | 3 | 5 |

Overflowing a target returns `409`; fix it by deleting a line or editing another one to end
sooner. There is no soft-delete flag — `DELETE` is permanent.

#### 8.6.1 `GET /admin/broadcasts`

Query: `kind` (optional, `announcement` | `link`).

Response `200`:

```json
{
  "broadcasts": [
    {
      "id": 1,
      "kind": "announcement",
      "body": "Buses depart at 7:30am",
      "url": null,
      "committee_name": null,
      "position": 0,
      "starts_at": null,
      "ends_at": "2026-10-05T18:00:00",
      "created_at": "2026-10-03T21:16:00",
      "updated_at": null
    }
  ]
}
```

Field notes:
- Editor view: ended rows are included, so they can still be edited or deleted.

#### 8.6.2 `GET /admin/committees`

Response `200`: `["DISEC", "WHO"]` — committee names, for the target picker.

#### 8.6.3 `POST /admin/broadcasts`

Request:

```json
{
  "kind": "link",
  "body": "Conference schedule",
  "url": "https://example.com/schedule",
  "committee_name": "DISEC",
  "position": 0,
  "starts_at": null,
  "ends_at": null
}
```

Response `201`: one broadcast entry, as in §8.6.1.

Field notes:
- `body` is the announcement text, or the link's label; it may not be blank.
- `url` is required for a `link` and rejected on an `announcement`.
- `committee_name` must be an existing committee (`404` otherwise).
- `ends_at` must be after `starts_at` when both are given (`400`).
- A create that would exceed the target's capacity returns `409`.

#### 8.6.4 `PATCH /admin/broadcasts/{id}`

Request: any subset of `body`, `url`, `committee_name`, `position`, `starts_at`, `ends_at`.
Only the keys present are applied, so `"ends_at": null` clears the end date while omitting
it leaves it alone. `kind` is fixed at creation.

Response `200`: the updated broadcast entry. The capacity is re-checked against the new
target and schedule, so moving a line to a busier committee can return `409`; `404` if the
id does not exist.

#### 8.6.5 `DELETE /admin/broadcasts/{id}`

Response `204` with no body. Permanent; `404` if the id does not exist.

### 8.7 Conference checklist

The **Conference Action Checklist** panel on the advisor dashboard (§4.1) is split across two
tables, and the split is the whole point:

| table | holds | scope |
| --- | --- | --- |
| `conference_checklist` | `id`, `label`, `position` | every school shares these lines |
| `checklist_progress` | `school_id`, `item_id`, `completed` | one row per school that has ticked a line; a pair with no row means "not done" |

So the labels are edited once, while each school's ticks are its own — Lincoln paying its
invoice does not tick Rival's box. Both are edited from the **Displays** tab, under
*Advisors*.

Because `checklist_progress.item_id` points at `conference_checklist.id`, the admin route
**reconciles lines by id**: a line sent with an id is updated in place (so its schools' ticks
survive a rename), a line with no id is created, and a line that is absent from the request
is deleted along with every school's progress for it. Labels must be unique,
case-insensitively, so a line can also be addressed by name.

Limits: at most **20** lines, each label 200 characters or fewer after trimming, no blank
labels and no duplicates (`400` otherwise).

#### 8.7.1 `POST /admin/schools`

Creates a school **and its advisor account**, and issues the advisor's login hash.

```json
{
  "school_name": "Lincoln High School",
  "school_address": "1 Main St",
  "city": "San Jose",
  "state": "CA",
  "zip_code": "95112",
  "advisor_name": "Jane Doe",
  "advisor_phone": "555-0100",
  "advisor_email": "jane@lhs.edu",
  "head_delegate_name": "Alex Smith",
  "head_delegate_email": "alex@lhs.edu",
  "head_delegate_phone": "555-0101",
  "payment_status": "unpaid",
  "invoiceURL": null
}
```

Response `201`: `{ "id": 7, "name": "Lincoln High School", "advisor_hash": "8987407363cd1356" }`
— `id` is `schools.account_id`, i.e. the advisor's account id.

Field notes:
- **A school cannot exist without an advisor**: `schools.account_id` *is* its primary key. The
  advisor account is created with no password, so the advisor claims the hash through
  **First-Time Register** on the login screen — the same flow as a delegate. There is no
  separate "create advisor" step.
- `advisor_hash` is the only chance the admin is guaranteed to see the code; it is also
  returned by `GET /admin/schools` afterwards, so it can be recovered.
- `payment_status` is one of `paid`, `partially paid`, `unpaid` (default `unpaid`);
  `invoiceURL` is optional.
- `400` when a required detail is blank (the message names the fields), `409` when the
  school name is taken. Names are not merged: the name is what ties a school's delegates,
  papers and ticks together.
- Delegate hashes for the school come afterwards from `POST /admin/hashes`. Minting does
  **not** create a school; an unknown name is a `404` pointing here.

#### 8.7.2 `GET /admin/schools`

Response `200`:
`{ "schools": [ { "id": 7, "name": "Lincoln High School", "advisor_hash": "8987407363cd1356" } ] }`
— `id` is `schools.account_id`, `advisor_hash` is the advisor's login code (admin-only, so
unmasked). Used by the progress picker, the school list in the Hash Management tab, and by a
script that needs either the ids or the codes.

#### 8.7.3 `GET /admin/checklist`

The shared lines, in display order.

```json
{ "items": [ { "id": 3, "label": "Submit position papers" } ] }
```

#### 8.7.4 `PUT /admin/checklist`

Request — the whole set of lines, in the order they should appear:

```json
{
  "items": [
    { "id": 3, "label": "Submit every position paper" },
    { "label": "Book the bus" }
  ]
}
```

Field notes:
- `id` omitted creates a new line; `id` present renames/reorders the existing one and keeps
  its ticks. Line `1` above is deleted, and with it every school's tick for it.
- Response `200`: the saved lines, as in §8.7.3; `{"items": []}` clears the checklist for
  everyone. `400` for a blank, over-long or duplicate label, a repeated id, or more than 20
  lines; `404` for an unknown id.

#### 8.7.5 `GET /admin/schools/{id}/checklist`

One school's checklist: every shared line, plus that school's tick.

```json
{
  "school_id": 7,
  "school_name": "Lincoln High School",
  "items": [ { "id": 3, "label": "Submit position papers", "completed": true } ]
}
```

Field notes:
- `school_name` is echoed so a script can confirm it addressed the school it meant to.
- `404` if the school does not exist.

#### 8.7.6 `PATCH /admin/schools/{id}/checklist`

Tick or untick lines for one school.

```json
{
  "items": [
    { "id": 3, "completed": true },
    { "label": "Pay the conference fee", "completed": false }
  ]
}
```

Field notes:
- **Partial**: lines not listed keep their current state, so a script can set one line
  without knowing the rest. The admin UI sends every line, which amounts to a full save.
- Each entry gives **exactly one** of `id` or `label` (the label is matched
  case-insensitively after trimming); `completed` is required. `400` if both or neither is
  given, `404` for an unknown line or school.
- Response `200`: the school's checklist afterwards, as in §8.7.5.
- Idempotent, so it is safe to replay. A script driving it:

```python
import requests

BASE = "https://your-host/api"
headers = {"Authorization": f"Bearer {token}"}

# tick a line by name, leaving every other line as it is
requests.patch(
    f"{BASE}/admin/schools/7/checklist",
    headers=headers,
    json={"items": [{"label": "Pay the conference fee", "completed": True}]},
    timeout=10,
).raise_for_status()
```

#### 8.7.7 `PATCH /admin/checklist/progress`

The same ticks applied to many schools in one request — the dashboard's "select all schools"
case.

```json
{
  "school_ids": [1, 2, 3],
  "items": [
    { "id": 3, "completed": true },
    { "label": "Pay the conference fee", "completed": false }
  ]
}
```

Field notes:
- `school_ids` **omitted (or `null`) means every school** — that is the "one click, all
  schools" path rather than a special school id.
- `items` follows the same rules as §8.7.6: exactly one of `id` or `label` per entry, matched
  case-insensitively after trimming.
- One transaction for all of it: an unknown school (`404`) or line (`404`) rejects the whole
  call, so there is never a half-ticked conference. `partial` semantics are per *line*, not
  per school — lines that are not listed keep whatever they had.
- Response `200`: `{ "schools": 3, "lines": 2 }` — how many schools were written and how many
  lines were applied. Re-read §8.7.5 per school (or the dashboard's own overview) for state.

### 8.8 Conference timeline

The schedule shown on every chair's committee overview (§5.1) is a single conference-wide list
in `timeline_events`, edited from the admin **Timeline** tab. It is universal — every committee
runs on the same schedule — and purely time-based: there is no completion flag and no per-chair
tick, because the chair dashboard derives each event's state by comparing its time with the
clock. Events are **instantaneous checkpoints**, so there are only two states: `Upcoming` before
the time, `Completed` after it. There is no "in progress" state, and no event window that runs
until the next one.

The payload carries no order: events come back sorted by `starts_at` ascending, which is the
order the view renders them in. Nothing depends on consecutive events being adjacent in time.

Limits: at most **30** events, each label 200 characters or fewer after trimming, no blank
labels, and `starts_at` must be **naive UTC** — an aware value with a timezone suffix is
rejected (`400`) rather than silently shifted by the database session's offset.

**One row is pinned: `Conference Start`.** Its time *is* the conference's start, so the header
countdown (§9) reads it, and it can be re-dated but **not removed or renamed** — `PUT` rejects
an edit that drops it with `400`. Because the payload carries no ids, it is matched by
`(phase, label)`. `crud/seed.py` inserts it (with a placeholder date) so every database has
one; the placeholder is meant to be replaced from the **Displays** tab, under *Chairs*.

#### 8.8.1 `GET /admin/timeline`

```json
{
  "events": [
    { "id": 3, "phase": "preConference", "label": "Conference Start", "starts_at": "2026-10-09T18:00:00", "pinned": true },
    { "id": 4, "phase": "preConference", "label": "Opening Ceremony", "starts_at": "2026-10-09T19:30:00", "pinned": false }
  ]
}
```

Field notes:
- `starts_at` is naive UTC here, matching every other admin payload, so it round-trips through
  `PUT` unchanged. §5.1 is where it gains the explicit offset the browser needs.
- `pinned` marks the one line the editor must not let you delete or rename. The view disables
  its phase and label inputs and hides its ✕.

#### 8.8.2 `PUT /admin/timeline`

Request — the whole schedule; nothing references an event, so it is replaced outright:

```json
{
  "events": [
    { "phase": "preConference", "label": "Registration", "starts_at": "2026-10-09T15:00:00" },
    { "phase": "duringConference", "label": "Committee Session 1", "starts_at": "2026-10-10T09:00:00" }
  ]
}
```

Field notes:
- `phase` is `preConference` or `duringConference`; `id` is not accepted (events have no
  identity to preserve).
- Submission order is irrelevant — the response is sorted by time.
- The pinned `Conference Start` line must be present and keep its label and phase; omitting it
  or renaming it is a `400` ("…is the conference's start and cannot be removed or renamed.
  Change its time instead."), and **nothing is deleted** when that happens.
- Response `200`: the saved events, as in §8.8.1. `{"events": []}` clears everything *except*
  the pinned line, which is why an empty schedule is a `400` rather than a wipe.

### 8.9 Existing Schools — one school in detail

The **Existing Schools** section of the **Schools Management** tab in
`AdminDashboardView.vue` (it sits under the create-a-school and mint-delegates cards). The
dropdown is populated from `GET /admin/schools` (§8.7.2); selecting a school loads only that
school's data.

#### 8.9.1 `GET /admin/schools/{id}`

```json
{
  "id": 7,
  "advisor_hash": "63d391ca027f0763",
  "school": {
    "school_name": "Lincoln High", "school_address": "1 Main St", "city": "San Jose",
    "state": "CA", "zip_code": "95112", "advisor_name": "Jane Doe",
    "advisor_phone": "+1-555-0100", "advisor_email": "jane@lhs.edu",
    "head_delegate_name": "Alex Smith", "head_delegate_email": "alex@lhs.edu",
    "head_delegate_phone": "555-0101", "payment_status": "unpaid", "invoiceURL": null
  },
  "delegates": [
    {
      "account_id": 12, "name": "Lincoln High - #1",
      "country": "France", "committee": "DISEC", "hash": "9fa9de7f41e33d6b",
      "paper_status": "graded", "paper_grade": "18/20", "has_paper": true
    }
  ]
}
```

Field notes:
- `id` is `schools.account_id`, as everywhere else. `404` for an unknown id.
- Delegates are ordered by committee then country. `paper_status` comes straight from the
  delegate row, so it cannot drift from what chairs see.
- `has_paper` is about the **file**, not the row: a paper row whose bytes went missing reads
  `false`, which is the case an admin needs to see.
- `name` is the stored label (`"<school> - #<key>"`), and it is rewritten when the school is
  renamed (§8.9.2).

#### 8.9.2 `PATCH /admin/schools/{id}`

Body: any subset of `school`'s fields above. Only the fields present are applied — the same
partial-update shape as §8.6.4.

- Response `200`: the whole detail object of §8.9.1, so the view refreshes in one step.
- `400` if a field is sent blank, if `payment_status` is not `paid` / `partially paid` /
  `unpaid`, if no fields are sent, or if a rename would push a delegate label past 100
  characters.
- `409` if the new `school_name` is already taken.
- `422` for over-long values (see Global Conventions).
- **Renaming rewrites delegate labels**: `"<old> - #1"` becomes `"<new> - #1"` for every
  delegate whose label still carries the old prefix, so the hash lists never show a school
  that no longer exists.

#### 8.9.3 `PATCH /admin/schools/{school_id}/delegates/{account_id}`

Body: `{ "country": "Brazil", "committee": "UNHRC" }` — either may be omitted.

- Response `200`: the updated delegate entry (the shape from §8.9.1's `delegates[]`).
- `404` if the delegate is not part of `school_id` (the path is checked, so a wrong school id
  cannot edit another school's delegate).
- `409` if another delegate already holds that `(committee, country)` — there is no database
  constraint for it, so the rule is enforced here, mirroring `POST /admin/hashes`.
- The target committee must already exist (§8.10); an unknown one is a `404` and the
  delegate is left where it was.
- The hash is **not** writable here: use `POST /admin/hashes/regenerate/delegate` (§8.4.2),
  which the view calls with the row's current committee and country.

#### 8.9.4 `DELETE /admin/schools/{id}?confirm=<school name>`

`confirm` must repeat the school's current name exactly (URL-encoded); anything else is a
`400`. The dialog lives in the browser, so the server checks intent itself.

Response `200`:

```json
{ "school": "Lincoln High", "delegates_deleted": 12, "files_deleted": 7 }
```

- Removes the delegates, their `position_papers` rows, their sessions, their stored PDFs, the
  advisor account **and** the school row (the last two by cascade).
- Delegate rows are deleted before the advisor account, because `delegates.school_id ->
  schools` is `NO ACTION`; the other order fails on a real database.
- `404` for an unknown id. There is no soft delete and no undo — `pg_dump` is the net.

### 8.10 Committees — create, rename, chairs, delegate removal

The **Committees** tab in `AdminDashboardView.vue`. `GET /admin/committees` (§8.6.2) still
returns plain names and is what the dropdown and every committee field's `<datalist>` use.

**A delegate's committee must already exist.** `POST /admin/hashes` no longer creates a
committee from the name it is given: an unknown one returns `404`
`"Unknown committee '<name>'. Create it on the Committees tab first."` and no row is created.
The same rule applies when §8.9.3 moves a delegate to another committee.

A committee has two optional descriptive fields besides its name: `committee_type` (e.g.
"General Assembly", up to 50 chars) and `topic` (e.g. "Nuclear disarmament", up to 200).

It also has one setting, `double_delegation` (boolean, default `false`). When it is on, every
delegation in the committee is a pair of delegates that shares one sign-in, and every delegate
count for the committee is doubled to count people: the admin Diagnostics counts (§8.1), the
advisor roster total (§3.1), and the chair overview's registered/total counters (§5.1). The
`delegates` table still holds one row (and one hash) per delegation; the flag is what tells
the counts that each row represents two people. Turning it on or off changes every count
immediately, and does not touch stored delegates or papers.

#### 8.10.1 `POST /admin/committees`

```json
{ "committee_name": "DISEC", "committee_type": "General Assembly", "topic": "Nuclear disarmament", "double_delegation": false }
```

Response `201`: the detail shape of §8.10.2. `400` blank name, `409` name taken (the name is
the primary key), `422` over-long. `double_delegation` may be omitted; it defaults to `false`.

#### 8.10.2 `GET /admin/committees/{committee_name}`

```json
{
  "committee_name": "DISEC",
  "committee_type": "General Assembly",
  "topic": "Nuclear disarmament",
  "double_delegation": false,
  "chairs": [
    { "account_id": 4, "name": "Alex Chair", "email": "alex@lhs.edu", "hash": "f2be0f1a16e7d084" }
  ],
  "delegates": [
    {
      "account_id": 12, "name": "Lincoln High - #1", "country": "France",
      "school_name": "Lincoln High", "hash": "9fa9…", "paper_status": "graded",
      "paper_grade": "18/20", "has_paper": true
    }
  ]
}
```

Delegates are ordered by school then country — `school_name` is included because a committee
spans several schools, so two "France" rows are otherwise indistinguishable. Chairs are
ordered by name. `404` for an unknown committee.

#### 8.10.3 `PATCH /admin/committees/{committee_name}`

Body: any subset of `committee_name`, `committee_type`, `topic`, `double_delegation` (`null`
clears the two optional text fields; `false` turns double delegation off). Response `200`: the
detail shape after the change.

- `409` when renaming to a taken name, `400` blank, `422` over-long.
- **Renaming repoints every child in one transaction**: the delegates in it, its chairs, and
  any announcement scoped to it (`broadcasts.committee_name`). Nothing in the schema cascades
  on update, so the order is: insert the new row, update the three child tables, delete the
  old row. A failure anywhere leaves the old name intact. The new row carries
  `double_delegation` across, so a rename never silently resets the setting.

#### 8.10.4 `POST /admin/committees/{committee_name}/chairs`

```json
{ "name": "Alex Chair", "email": "alex@lhs.edu" }
```

Response `201`: `{ "account_id": 4, "name": "Alex Chair", "email": "...", "hash": "f2be…" }` —
the hash is handed out here and nowhere else.

The chair account is created with `password_hash` NULL, so the chair claims the hash with
"First-Time Register", exactly as an advisor does for a school. `404` unknown committee.

#### 8.10.5 `PATCH /admin/committees/{committee_name}/chairs/{account_id}`

Body: `{ "name": "...", "email": "..." }`, either optional. Response `200`: the chair entry.
`404` when the chair is not part of that committee. The account's display name is kept in
step with the profile name, so the login response shows the edit.

#### 8.10.6 `DELETE /admin/committees/{committee_name}/chairs/{account_id}`

Response `204`. Removes the chair profile row and the account, which cascades their sessions.
`404` when the chair is not in that committee.

#### 8.10.7 `DELETE /admin/committees/{committee_name}/delegates/{account_id}`

Query: `confirm` (required) — the delegate's current country, exactly.

```
DELETE /admin/committees/DISEC/delegates/42?confirm=France
```

Response `200`:

```json
{
  "delegate": "France",
  "committee": "DISEC",
  "school": "Lincoln High",
  "files_deleted": 1,
  "files_failed": 0
}
```

Removes the delegate row, the account (cascading sessions and paper rows) and unlinks the
stored PDFs. Also written to the **business** log as `delegate.deleted`, as well as the
technical one.

- `confirm` mirrors §8.9.2: the dialog lives in the browser, so the server checks intent
  itself. Missing → `422`; wrong → `400`
  (`"To delete a delegate, `confirm` must repeat their country exactly."`). The country is
  enough to identify the row because `(committee, country)` is unique.
- `404` when the delegate is not in that committee — the path is checked, so a wrong committee
  cannot remove someone else's delegate.
- `files_deleted` counts papers whose removal was attempted; `files_failed` counts those that
  could not be unlinked. The rows are already gone by then, so a non-zero `files_failed` means
  an orphaned file in `PAPER_UPLOAD_DIR`.
- A delegate with a graded paper is deleted like any other; the UI warns first.
- Country and committee *edits* stay in the Existing Schools view (§8.9.3).

#### 8.10.8 `POST /admin/hashes/regenerate/chair`

```json
{ "account_id": 4 }
```

Response `200`: `{ "name": "Alex Chair", "hash": "<new>" }`. Mints a new hash, clears the
chair's password, revokes their sessions, and the old hash and password stop working. Chairs
are identified by account id because they have no committee+country pair; delegate reissue
stays §8.4.2. As with delegates, the chair registers again with the new hash.

### 8.11 Rubrics — the grading and awards criteria

Both rubrics are conference-wide documents, stored as JSON and replaced as a whole. **The
read side is the chair's, deliberately**: `GET /chair/rubric` (§6.1) and
`GET /chair/awards/rubric` (§7.2) already accept the `admin` role, so the editor reads exactly
what the graders read and there is no second read route to keep in step.

#### 8.11.1 `PUT /admin/rubrics`

One or both documents. The two keys are independent: sending only `paper` leaves `awards`
alone, which is what lets each editor save without clobbering the other.

```json
{
  "paper": [
    { "id": "clarity", "label": "Clarity of Argument", "maxScore": 10 },
    { "id": "evidence", "label": "Use of Evidence", "maxScore": 15 }
  ],
  "awards": [
    {
      "id": "speaking",
      "label": "Speaking",
      "levels": [
        { "score": 4, "label": "Outstanding", "description": "Rare, sustained advocacy" },
        { "score": 2, "label": "Adequate", "description": "" }
      ]
    }
  ]
}
```

Field notes:
- Both keys are optional; `{}` is a `400`. `[]` explicitly empties a rubric, which is how the
  conference starts — and grading is refused while the paper rubric is empty (§6.3).
- `paper[].id` / `awards[].id` is what every recorded mark is filed under
  (`paper_rubric_grade`, `overall_rubric_scores`). Ids must be unique within a rubric; every
  criterion needs a non-blank label, and an awards criterion needs at least one labelled level.
- The dashboard never asks for an id: it derives a slug from the label the first time a
  criterion is saved and reuses that id on every later save, so renaming a label is a rename
  rather than a new criterion (and does not orphan the marks recorded under it).
- `paper[].maxScore` must be positive. An awards criterion's maximum is derived from its
  levels, so it is not sent.
- **`409`** when a submitted document drops or renames an id that already has recorded marks.
  The message names each id and how many delegates it would orphan, because those marks stay
  in the database but stop appearing in the delegates' breakdowns. Nothing is written on a
  refusal — both documents are saved in one transaction.
- `?force=true` saves anyway, for the case where a rubric really is being replaced mid-event.
- Response `200`: `{ "paper": [...], "awards": [...] }` — a re-read of both, in the shapes
  §6.1 and §7.2 publish, so the editor shows what the graders will see.

Storage: the `rubrics` table, one row per kind (`paper`, `awards`) with the document in an
`items` JSONB column. `crud/seed.py` and `crud/bootstrap.py` create the two rows from the old
`core/controls.py` lists (empty today); a database without them falls back to those defaults,
which is why an older deployment behaves exactly as before.

### 8.12 Password recovery — reissue the hash

There is no separate reset-password operation. A hash and a password are separate credentials
on the same account row, but reissuing the hash (`§8.4.2` for delegates, `§8.10.8` for
chairs) also sets `password_hash = NULL`, deletes every session and signs the account out.
The holder then registers again with the new hash through `POST /auth/register`
("First-Time Register") and chooses a new password; the old hash and old password both stop
working.

Advisors and admins have no role-specific reissue route. The CLI covers those accounts:

```bash
docker compose exec -T api python -m crud.reissue_hash --id <account_id>
```

### 9. Public meta — the header countdown

#### 9.1 `GET /api/conference`

**Unauthenticated** on purpose: the countdown sits in the global header, and the login page
shows the same app chrome, so this cannot depend on a token. It exposes only a date the
organisers publish anyway.

```json
{ "label": "Conference Start", "starts_at": "2026-12-01T06:00:00+00:00" }
```

Field notes:
- `starts_at` is the pinned timeline event's time, as ISO-8601 **with `+00:00`** — unlike the
  admin payloads, deliberately: the browser subtracts it from `Date.now()`, and a naive string
  would be read as local time and be off by the client's offset.
- `null` when the pinned event is missing; the header then renders no countdown rather than
  inventing a date.
- The countdown itself is client-side: `Frontend/src/components/ConferenceCountdown.vue` ticks
  once a second and switches to **"Conference is Live!"** at zero. Units are days, hours,
  minutes and seconds — months are not used, because a month has no fixed length.

#### 9.2 `GET /api/conference/links`

**Unauthenticated** like the login screen it serves. The buttons shown in the blue strip at
the top of the login screen, in `position` order.

```json
{ "links": [{ "id": 1, "label": "Main Website", "url": "https://scvmun.com", "position": 0 }] }
```

- `url` is either an absolute `http(s)` address (opened in a new tab with an exit icon) or a
  same-site path such as `/program` for a page inside this app.
- The Admin -> Displays overview includes the same list as `loginLinks`. Editing a
  destination is `PATCH /api/admin/login-links/{id}` with `{ "url": "https://..." }` (or a
  same-site path); `{ "label": "..." }` is also accepted. Invalid schemes and `//host`
  protocol-relative URLs are refused with `400`; unknown ids return `404`. Adding a button
  is `POST /api/admin/login-links` with `{ "label": "Program", "url": "/program" }`; it
  returns `201` with the new entry appended after the existing buttons.

#### 9.3 `GET /api/status/downtime?tz=UTC`

**Unauthenticated** public availability feed for the Site Status view. It exposes only the
same outage records the admin dashboard receives, plus the window they cover - never the
delegate, storage, traffic or login data that lives beside them on the admin route.

```json
{
  "windowDays": 30,
  "timeZone": "America/Los_Angeles",
  "windowStart": "2026-12-03T08:00:00+00:00",
  "windowEnd": "2027-01-01T21:35:00+00:00",
  "generatedAt": "2027-01-01T21:35:00+00:00",
  "events": [
    {
      "id": 1,
      "startIso": "2027-01-01T21:25:00+00:00",
      "endIso": "2027-01-01T21:30:00+00:00",
      "durationSeconds": 300,
      "reason": "site unreachable"
    }
  ]
}
```

Field notes:
- `tz` is the IANA zone whose local days the caller is displaying; it defaults to `UTC` and an
  unknown zone is a `400` with `{"message": "Unknown time zone."}`.
- The window is **today plus the previous 29 local days**, starting at local midnight
  (`windowStart`) and ending at the server's current instant (`windowEnd`/`generatedAt`).
- Events are full recorded incidents and may start before `windowStart`; a client drawing day
  blocks clips them at local-day boundaries. They are newest first and use the same `id`s and
  raw values as `downtimeEvents` on the admin route.
- The endpoint has no token or role requirement, and no database dependency. A fresh install
  with no `downtime.log` returns `events: []`, not an error.

---

## 9. Waivers — `WaiversView.vue` and the admin Waivers tab

A waiver is a form that lives in the app: a set of questions plus the role that must sign it.
Nothing is uploaded; the answers and the typed name are the record.

Two guarantees shape the API:

* **the signer list never carries answers.** `GET /waivers` returns status only, and the
  stored answers come from a separate `GET /waivers/{id}/signature`, so opening the tab does
  not transmit personal information.
* **a form is versioned.** Editing `questions` bumps `version` and appends a snapshot to
  `versions`; `PUT` then needs `confirmSigned` equal to the current signer count. Existing
  signatures are never rewritten - a resubmission by the signer is the only way the answers
  change.

### 9.1 `GET /waivers`

Forms assigned to the caller's role, active only. No answers.

```json
[
  {
    "id": 3,
    "title": "Medical & emergency release",
    "description": "Private; used only in an emergency.",
    "status": "pending | signed",
    "signedAt": "2026-11-28T18:04:00+00:00 | null",
    "amendedAt": "2026-11-29T14:12:00+00:00 | null",
    "dueAt": "2026-12-05 | null",
    "overdue": false,
    "questionCount": 4,
    "requiredCount": 2
  }
]
```

- `overdue` is the server's UTC-date comparison. Clients that show "due today" should compare
  `dueAt` against their own local date, or a form due today reads as overdue west of UTC.
- Audience match is `audience == role` or `"both"`.

### 9.2 `GET /waivers/{formId}`

The form to fill, with its version history. `404` when inactive or outside the caller's
audience - deliberately the same error, so a delegate cannot discover an advisor form.

```json
{
  "id": 3,
  "title": "string",
  "description": "string",
  "agreement": "string",
  "version": 2,
  "dueAt": "2026-12-05 | null",
  "overdue": false,
  "questions": [
    { "id": "q_8f3a2c", "label": "Emergency contact", "type": "short", "required": true }
  ],
  "versions": [
    {
      "version": 2,
      "label": "v2",
      "savedAt": "…",
      "title": "string",
      "description": "string",
      "agreement": "string",
      "questions": [],
      "isCurrent": true
    }
  ]
}
```

### 9.3 `GET /waivers/{formId}/signature`

The caller's own stored answers. `404` when they have not signed.

```json
{
  "id": 41,
  "formId": 3,
  "signatureName": "Alex Rivera",
  "signedAt": "2026-11-28T18:04:00+00:00",
  "amendedAt": "2026-11-29T14:12:00+00:00 | null",
  "formVersion": 2,
  "answers": { "q_8f3a2c": "Dana Rivera", "q_91b770": "" },
  "amendments": [
    { "answers": {}, "formVersion": 1, "signatureName": "…", "signedAt": "…" }
  ]
}
```

`amendments` holds earlier submissions, newest last, capped at 10.
`formVersion` names the version whose **wording** (title, description, agreement and questions)
this person signed; the client renders that version's text, not the current one.

### 9.4 `POST /waivers/{formId}/sign`

Sign, or amend an existing signature. The row is upserted, not duplicated.

```json
{ "signatureName": "Alex Rivera", "answers": { "q_8f3a2c": "Dana Rivera" } }
```

Response `200`: `{ "resubmitted": true, "signedAt": "…", "amendedAt": "…" }`

- `signedAt` is always the first signature; `amendedAt` is the latest resubmission.
- Unknown question id, missing required answer, blank name, over-long answer → `400` with the
  server's own message (the message names the question label or the id).
- Form inactive / wrong audience → `404`.
- Limits: 2 000 characters for `short`, 20 000 for `long`.

### 9.5 `GET /admin/waivers`

```json
[
  {
    "id": 3, "title": "string", "audience": "delegate | advisor | both",
    "dueAt": "2026-12-05 | null", "active": true, "version": 2,
    "questionCount": 4, "signatureCount": 12, "overdue": false
  }
]
```

### 9.6 `POST /admin/waivers`

```json
{
  "title": "string",
  "description": "string",
  "agreement": "string",
  "audience": "delegate | advisor | both",
  "dueAt": "2026-12-05 | null",
  "questions": [
    { "label": "Emergency contact", "type": "short", "required": true }
  ]
}
```

Response `201` with the form detail. `agreement` is the statement shown directly above the
signature field; it is optional and defaults to empty (the block is hidden). A question without
`id` gets one minted; ids must be unique. Shapes Pydantic rejects (empty `questions`, `type: "number"`) are `422`.

### 9.7 `GET /admin/waivers/{formId}`

The form detail: the summary fields above plus `description`, `agreement`, `questions`, `versions`
(each with `isCurrent`) and `signedVersions` (`{"1": 12, "2": 3}`) - which is what the
editor's warning banner reports.

### 9.8 `PUT /admin/waivers/{formId}`

Same body as 9.6 plus `confirmSigned`.

**Every change to what a signer reads bumps `version`** - title, description, agreement wording,
audience and any change to `questions` - and requires `confirmSigned` to equal the current
signer count; `409` otherwise, with the count in the message. The previous version stays in
`versions` with its own title, description and agreement, so a signature can always be read
against the text it was given under.

`dueAt` is the one exception: moving a deadline is scheduling, not consent, so it does not bump
the version.

### 9.9 `PATCH /admin/waivers/{formId}`

```json
{ "active": false }
```

Archives or republishes. Archived forms disappear from the signer tab and cannot be signed;
their signatures are kept.

### 9.10 `DELETE /admin/waivers/{formId}`

`204` for a form with no signatures; `409` when signatures exist - archive it instead.

### 9.11 `GET /admin/waivers/signatures`

Every signature, sorted by school, then advisors before delegates, then person. This is the
admin's validity list: `signatureName` is the typed name to compare against the person.
Carries no answers.

Query: `formId` (optional), `school` (optional, exact name).

```json
[
  {
    "id": 41, "formId": 3, "formTitle": "Medical & emergency release",
    "school": "Lincoln High", "role": "delegate", "person": "France (DISEC)",
    "signatureName": "Alex Rivera",
    "signedAt": "…", "amendedAt": "… | null", "formVersion": 2,
    "dueAt": "2026-12-05 | null", "overdue": true
  }
]
```

### 9.12 `GET /admin/waivers/signatures/{signatureId}`

The one endpoint that returns somebody's answers to an admin, one row at a time.

```json
{ "signature": { … 9.3 … }, "form": { … 9.5 row … }, "versions": [ … 9.2 … ] }
```

`versions` carries every version of the form, current flagged, each with the title, description,
agreement and questions as they were at that version - so the view can switch between them
without another request.

### 9.13 `DELETE /admin/waivers/signatures/{signatureId}`

`204`. Removes one signature so the person can sign again; the form and other signatures are
untouched. `404` for an unknown id.

---

## 10. Event Program — `EventProgramView.vue` and Admin -> Event Program

The page's text is one JSONB document (`program_content`, singleton row `id = 1`). Uploaded
images have their own rows (`program_images`) and their bytes live on the server filesystem
under `PROGRAM_IMAGE_DIR` (`/data/program-images` in the Docker image). A document refers
to an image by id; every response expands that to `{id, url, alt}` where `url` is
`/api/program/images/{id}`.

### 10.1 `GET /api/program`

**Unauthenticated** like the page it serves. Returns the whole document, including the
image URLs. A missing `program_content` row reads as the default document, so an older
deployment works before the seed script has run. Shape:

```json
{
  "released": true,
  "conferenceName": "SCVMUN Munster",
  "letter": {
    "title": "Letter from the Secretary General",
    "body": "Dear delegates...",
    "members": [],
    "topImage": null,
    "bottomImage": null
  },
  "specialThanks": { "title": "...", "body": "...", "members": [{ "name": "...", "role": "..." }], "topImage": null, "bottomImage": null },
  "directors": { "title": "...", "body": "...", "members": [], "topImage": null, "bottomImage": null },
  "schedule": [
    { "title": "Day 1", "date": "...", "topImage": null, "bottomImage": null, "items": [{ "time": "09:00", "title": "...", "location": "..." }] }
  ],
  "committeeMap": {
    "title": "Committee Rooms",
    "placeholder": "...",
    "committees": [{ "name": "DISEC", "image": null, "pingUrl": "https://maps.app.goo.gl/..." }]
  },
  "guestSpeaker": { "title": "...", "body": "...", "members": [], "topImage": null, "bottomImage": null },
  "fundraiser": { "title": "...", "body": "...", "members": [], "topImage": null, "bottomImage": null },
  "importantNotes": { "title": "...", "body": "...", "members": [], "topImage": null, "bottomImage": null },
  "restaurants": {
    "title": "Nearby Restaurants",
    "items": [{ "name": "The Corner Café", "description": "A short paragraph...", "pingUrl": "https://maps.app.goo.gl/..." }]
  }
}
```

- `released` is the Admin -> Event Program "Display program" switch. While it is off the
  endpoint answers with just:

  ```json
  { "released": false, "message": "Program not released yet" }
  ```

  so the public page can show that notice without revealing the draft content. The admin
  read (§10.3) still returns the full document with `"released": false`.
- Text sections (`letter`, `specialThanks`, `directors`, `guestSpeaker`, `fundraiser`,
  `importantNotes`) have the same shape. `members` is the adjustable list used by Special
  Thanks and Directors. `topImage` / `bottomImage` (and each schedule day's images) are
  `{id, url, alt}` or `null`.
- `committeeMap.committees` is the dropdown list; each entry's `image` is what the map
  displays when that committee is selected. `pingUrl` is an optional absolute `http(s)`
  Google Maps ping link; when set, the public page shows an **Open in GPS** button below
  the image.
- `restaurants.items` is the nearby-restaurants list. `pingUrl` is optional; when set it
  must be an absolute `http(s)` Google Maps (or similar) link and opens in a new tab.
  `description` is a plain-text paragraph, up to 5,000 characters.

### 10.2 `GET /api/program/images/{imageId}`

Serves the uploaded image bytes from the filesystem. `404` when the row or file is missing.

### 10.3 `GET /api/admin/program`

Admin only. Returns the same shape as §10.1, so the editor can read what the page reads.

### 10.4 `PUT /api/admin/program`

Admin only. Sends the whole document back. In image slots send `{ "id": <image id>, "alt": "..." }`
(the `url` from a read is ignored and derived again). A referenced image id that no longer
exists is a `400`. Images that were referenced by the old saved document but are absent
from the new one are deleted after the new document commits.

### 10.5 `POST /api/admin/program/images`

Admin only, multipart field name `image`. Accepted are JPEG, PNG, WebP and GIF (the type is
sniffed from the bytes; SVG is refused). The limit is `PROGRAM_IMAGE_MAX_MB`, default 5;
larger uploads are `413`. Response `201`:

```json
{ "id": 12, "url": "/api/program/images/12", "alt": "" }
```

The admin editor then stores that id in one of the document's image slots and saves the
document. Uploading before the program save is expected; a new upload not yet referenced by
the saved document can be deleted with §10.6.

### 10.6 `DELETE /api/admin/program/images/{imageId}`

Admin only. Deletes an image row and its file. `409` while the saved document still refers
to it (remove the reference and save the program instead). Success returns
`{ "deleted": true }`; an unknown id is `404`.

### 10.7 `PATCH /api/admin/program/release`

Admin only. Flips the "Display program" switch without touching the content document:

```json
{ "released": false }
```

Response: `{ "released": false }`. While off, public `GET /api/program` returns
`{ "released": false, "message": "Program not released yet" }`; turning it back on restores
the full document immediately. A database that has never saved a program has no row and is
treated as released, preserving the pre-toggle behaviour.

## Quick Reference

| # | View | Method | Path (relative to `/api`) | Response |
| --- | --- | --- | --- | --- |
| 1 | Auth | POST | `/auth/login` | `{user, token}` |
| 2 | Auth | POST | `/auth/logout` | (204, no body) |
| 3 | Auth | POST | `/auth/register` | `{user, token}` |
| 4 | Delegate | GET | `/delegate/my-assignment` | dashboard object |
| 5 | Delegate | POST | `/delegate/upload-paper` | (ignored) |
| 6 | Delegate | GET | `/delegate/my-paper` | blob PDF |
| 7 | Advisor | GET | `/advisor/delegates` | `{delegates[], total}` |
| 8 | Advisor | GET | `/advisor/delegates/{id}/paper` | blob PDF |
| 9 | Advisor | POST | `/advisor/verify-hashes` | `{delegates[]}` |
| 10 | Advisor | GET | `/advisor/school` | `{school, billing, checklist}` |
| 11 | Chair | GET | `/chair/committee/overview` | overview object |
| 12 | Chair | GET | `/chair/rubric` | `[{id, label, maxScore}]` |
| 13 | Chair | GET | `/chair/delegates` | delegate array |
| 14 | Chair | POST | `/chair/papers/{id}/grade` | (ignored) |
| 15 | Chair | GET | `/chair/papers/{id}/download` | blob PDF |
| 16 | Chair | GET | `/chair/awards/options` | `[string]` |
| 17 | Chair | GET | `/chair/awards/rubric` | `[{id, label, levels[]}]` |
| 18 | Chair | GET | `/chair/awards/delegates` | delegate array |
| 19 | Chair | POST | `/chair/awards/{id}` | (ignored) |
| 20 | Admin | GET | `/admin/dashboard-stats` | stats object |
| 21 | Admin | GET | `/admin/logs/business.txt` | blob text |
| 22 | Admin | GET | `/admin/logs/technology.txt` | blob text |
| 23 | Admin | POST | `/admin/export/database.csv` | blob CSV |
| 24 | Admin | POST | `/admin/hashes` | `{hashes[]}` |
| 25 | Admin | POST | `/admin/hashes/regenerate/delegate` | `{name, hash}` |
| 26 | Admin | GET | `/admin/hashes?schoolName=` | `{hashes[]}` |
| 27 | Admin | GET | `/admin/awards` | `{committees[]}` |
| 28 | Admin | GET | `/admin/broadcasts?kind=` | `{broadcasts[]}` |
| 29 | Admin | POST | `/admin/broadcasts` | broadcast entry |
| 30 | Admin | PATCH | `/admin/broadcasts/{id}` | broadcast entry |
| 31 | Admin | DELETE | `/admin/broadcasts/{id}` | (204, no body) |
| 32 | Admin | GET | `/admin/committees` | `[string]` |
| 33 | Admin | GET | `/admin/schools` | `{schools[]}` |
| 34 | Admin | POST | `/admin/schools` | school entry incl. `advisor_hash` |
| 35 | Admin | GET | `/admin/checklist` | `{items[]}` |
| 36 | Admin | PUT | `/admin/checklist` | `{items[]}` |
| 37 | Admin | GET | `/admin/schools/{id}/checklist` | `{school_id, school_name, items[]}` |
| 38 | Admin | PATCH | `/admin/schools/{id}/checklist` | same as `GET` |
| 39 | Admin | GET | `/admin/timeline` | `{events[]}` |
| 40 | Admin | PUT | `/admin/timeline` | `{events[]}` |
| 41 | Admin | GET | `/admin/schools/{id}` | school detail + delegates |
| 42 | Admin | PATCH | `/admin/schools/{id}` | same as `GET` |
| 43 | Admin | PATCH | `/admin/schools/{id}/delegates/{aid}` | delegate entry |
| 44 | Admin | DELETE | `/admin/schools/{id}?confirm=` | deletion summary |
| 45 | Admin | POST | `/admin/committees` | committee detail |
| 46 | Admin | GET | `/admin/committees/{name}` | committee detail |
| 47 | Admin | PATCH | `/admin/committees/{name}` | committee detail |
| 48 | Admin | POST | `/admin/committees/{name}/chairs` | chair entry + hash |
| 49 | Admin | PATCH | `/admin/committees/{name}/chairs/{aid}` | chair entry |
| 50 | Admin | DELETE | `/admin/committees/{name}/chairs/{aid}` | (204, no body) |
| 51 | Admin | DELETE | `/admin/committees/{name}/delegates/{aid}` | removal summary |
| 52 | Admin | POST | `/admin/hashes/regenerate/chair` | `{name, hash}` |
| 53 | Admin | PUT | `/admin/rubrics` | both rubrics |
| 54 | Admin | PATCH | `/admin/checklist/progress` | `{schools, lines}` |
| 55 | Public | GET | `/conference` | `{label, starts_at}` |
| 56 | Delegate/Advisor | GET | `/waivers` | list, no answers |
| 57 | Delegate/Advisor | GET | `/waivers/{id}` | form + versions |
| 58 | Delegate/Advisor | GET | `/waivers/{id}/signature` | own answers |
| 59 | Delegate/Advisor | POST | `/waivers/{id}/sign` | `{resubmitted, signedAt, amendedAt}` |
| 60 | Admin | GET | `/admin/waivers` | form summaries |
| 61 | Admin | POST | `/admin/waivers` | form detail (201) |
| 62 | Admin | GET | `/admin/waivers/{id}` | form detail |
| 63 | Admin | PUT | `/admin/waivers/{id}` | form detail |
| 64 | Admin | PATCH | `/admin/waivers/{id}` | form detail |
| 65 | Admin | DELETE | `/admin/waivers/{id}` | (204, no body) |
| 66 | Admin | GET | `/admin/waivers/signatures` | rows by school |
| 67 | Admin | GET | `/admin/waivers/signatures/{id}` | signature + versions |
| 68 | Admin | DELETE | `/admin/waivers/signatures/{id}` | (204, no body) |
| 69 | Public | GET | `/conference/links` | `{links}` |
| 70 | Admin | PATCH | `/admin/login-links/{id}` | login-link entry |
| 71 | Public | GET | `/program` | program document |
| 72 | Public | GET | `/program/images/{id}` | image bytes |
| 73 | Admin | GET | `/admin/program` | program document |
| 74 | Admin | PUT | `/admin/program` | program document |
| 75 | Admin | POST | `/admin/program/images` | image entry `{id,url,alt}` |
| 76 | Admin | DELETE | `/admin/program/images/{id}` | `{deleted}` |
| 77 | Admin | PATCH | `/admin/program/release` | `{released}` |
| 78 | Public | POST | `/telemetry/visit` | (204, no body) |
| 79 | Public | GET | `/status/downtime` | 30-day availability report |

**Roles** (from the router): `delegate`, `advisor`, `chair`, `admin`. Chair views also accept
`admin`.
