// TEMPORARY mock layer for the Waivers UI.
//
// Every exported function mirrors the endpoint it will replace (WAIVERS_PLAN.md §4), so the
// swap is one file: replace each body with an apiClient call and drop this module. The data is
// deterministic so screenshots and manual passes are repeatable.

const wait = (ms = 180) => new Promise((resolve) => setTimeout(resolve, ms))

const fail = (status, message) => {
  const error = new Error(message)
  error.status = status
  throw error
}

// --- question sets, versioned like the real JSONB column ----------------------------

const medicalV1 = [
  { id: 'q_med1', label: 'Emergency contact name', type: 'short', required: true },
  { id: 'q_med2', label: 'Emergency contact phone', type: 'short', required: true },
  { id: 'q_med3', label: 'Known allergies or medical conditions', type: 'long', required: false }
]

const medicalV2 = [
  ...medicalV1,
  {
    id: 'q_med4',
    label: 'Insurance provider and policy number',
    type: 'short',
    required: true
  }
]

const conduct = [
  { id: 'q_c1', label: 'Full name', type: 'short', required: true },
  { id: 'q_c2', label: 'I agree to the conference code of conduct', type: 'long', required: true }
]

const chaperone = [
  { id: 'q_a1', label: 'Full name', type: 'short', required: true },
  { id: 'q_a2', label: 'Mobile number reachable during the conference', type: 'short', required: true },
  { id: 'q_a3', label: 'Anything the Secretariat should know about your delegation', type: 'long', required: false }
]

const FORMS = [
  {
    id: 1,
    title: 'Medical & emergency release',
    description:
      'Required before the first session. The Secretariat keeps this form private and only uses it in an emergency.',
    audience: 'delegate',
    dueAt: '2026-12-05',
    active: true,
    version: 2,
    questions: medicalV2,
    versions: [
      { version: 1, label: 'v1', savedAt: '2026-11-20T17:10:00+00:00', questions: medicalV1 },
      { version: 2, label: 'v2', savedAt: '2026-11-28T09:30:00+00:00', questions: medicalV2 }
    ]
  },
  {
    id: 2,
    title: 'Conference code of conduct',
    description:
      'Acknowledges the behaviour expected in committee, at the venue and online. Applies to delegates and advisors.',
    audience: 'both',
    dueAt: '2026-12-01',
    active: true,
    version: 1,
    questions: conduct,
    versions: [{ version: 1, label: 'v1', savedAt: '2026-11-18T12:00:00+00:00', questions: conduct }]
  },
  {
    id: 3,
    title: 'Advisor chaperone agreement',
    description:
      'Confirms the advisor will be on site and reachable for the duration of the conference.',
    audience: 'advisor',
    dueAt: null,
    active: true,
    version: 1,
    questions: chaperone,
    versions: [{ version: 1, label: 'v1', savedAt: '2026-11-18T12:05:00+00:00', questions: chaperone }]
  }
]

const SIGNATURES = [
  {
    id: 101,
    formId: 2,
    school: 'Lincoln High School',
    role: 'advisor',
    person: 'Dana Whitlock',
    signatureName: 'Dana Whitlock',
    signedAt: '2026-11-21T16:22:00+00:00',
    amendedAt: null,
    formVersion: 1,
    answers: { q_c1: 'Dana Whitlock', q_c2: 'I have read and will follow the code of conduct.' },
    amendments: []
  },
  {
    id: 102,
    formId: 1,
    school: 'Lincoln High School',
    role: 'delegate',
    person: 'France (DISEC)',
    signatureName: 'Alex Rivera',
    signedAt: '2026-11-28T18:04:00+00:00',
    amendedAt: null,
    formVersion: 2,
    answers: {
      q_med1: 'Dana Rivera',
      q_med2: '555-0134',
      q_med3: 'Mild peanut allergy',
      q_med4: 'Kaiser — KP-88213'
    },
    amendments: []
  },
  {
    id: 104,
    formId: 2,
    school: "St. Mary's Academy",
    role: 'delegate',
    person: 'Italy (SOCHUM)',
    signatureName: 'Sofia Bianchi',
    signedAt: '2026-11-25T09:40:00+00:00',
    amendedAt: '2026-11-29T14:12:00+00:00',
    formVersion: 1,
    answers: {
      q_c1: 'Sofia Bianchi',
      q_c2: 'I agree, and I have read the amendments about photography.'
    },
    amendments: [
      {
        signatureName: 'Sofia B.',
        formVersion: 1,
        signedAt: '2026-11-25T09:40:00+00:00',
        answers: { q_c1: 'Sofia B.', q_c2: 'I agree.' }
      }
    ]
  }
]

// The signed-in person for each role, so the signer view has deterministic state.
const ME = {
  delegate: { person: 'France (DISEC)', name: 'Alex Rivera', school: 'Lincoln High School' },
  advisor: { person: 'Dana Whitlock', name: 'Dana Whitlock', school: 'Lincoln High School' }
}

const audienceMatches = (form, role) => form.audience === 'both' || form.audience === role

// Local calendar date: a form due "today" must not read as overdue just because the
// browser is west of UTC and it is already tomorrow in UTC.
const today = () => {
  const now = new Date()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  return `${now.getFullYear()}-${month}-${day}`
}
const isOverdue = (form) => Boolean(form.dueAt) && form.dueAt < today()

const mySignature = (formId, role) =>
  SIGNATURES.find((row) => row.formId === formId && row.person === ME[role].person)

const signatureCount = (formId) => SIGNATURES.filter((row) => row.formId === formId).length

// --- signer side ---------------------------------------------------------------

export async function listMyWaivers(role) {
  await wait()
  return FORMS.filter((form) => form.active && audienceMatches(form, role)).map((form) => {
    const signed = mySignature(form.id, role)
    return {
      id: form.id,
      title: form.title,
      description: form.description,
      status: signed ? 'signed' : 'pending',
      signedAt: signed?.signedAt || null,
      amendedAt: signed?.amendedAt || null,
      dueAt: form.dueAt,
      overdue: isOverdue(form),
      questionCount: form.questions.length,
      requiredCount: form.questions.filter((q) => q.required).length
    }
  })
}

export async function getWaiver(formId, role) {
  await wait()
  const form = FORMS.find((row) => row.id === Number(formId))
  if (!form || !form.active || !audienceMatches(form, role)) fail(404, 'That form is not available.')
  return { ...form }
}

export async function getMySignature(formId, role) {
  await wait()
  const signed = mySignature(Number(formId), role)
  if (!signed) fail(404, 'You have not signed this form.')
  return { ...signed }
}

export async function signWaiver(formId, role, { signatureName, answers }) {
  await wait(260)
  const existing = mySignature(Number(formId), role)
  if (existing) {
    existing.amendments.push({
      signatureName: existing.signatureName,
      formVersion: existing.formVersion,
      signedAt: existing.signedAt,
      answers: { ...existing.answers }
    })
    existing.answers = { ...answers }
    existing.signatureName = signatureName
    existing.formVersion = FORMS.find((form) => form.id === Number(formId)).version
    existing.amendedAt = new Date().toISOString()
    return { resubmitted: true, signedAt: existing.signedAt, amendedAt: existing.amendedAt }
  }
  SIGNATURES.push({
    id: Math.max(...SIGNATURES.map((row) => row.id)) + 1,
    formId: Number(formId),
    school: ME[role].school,
    role,
    person: ME[role].person,
    signatureName,
    signedAt: new Date().toISOString(),
    amendedAt: null,
    formVersion: FORMS.find((form) => form.id === Number(formId)).version,
    answers: { ...answers },
    amendments: []
  })
  return { resubmitted: false }
}

export function currentSigner(role) {
  return ME[role]
}

// --- admin side ----------------------------------------------------------------

export async function listForms() {
  await wait()
  return FORMS.map((form) => ({
    id: form.id,
    title: form.title,
    audience: form.audience,
    dueAt: form.dueAt,
    active: form.active,
    version: form.version,
    questionCount: form.questions.length,
    signatureCount: signatureCount(form.id)
  }))
}

export async function getForm(id) {
  await wait()
  const form = FORMS.find((row) => row.id === Number(id))
  if (!form) fail(404, 'No such form.')
  return {
    ...form,
    signatureCount: signatureCount(form.id),
    signedVersions: SIGNATURES.filter((row) => row.formId === form.id).reduce((acc, row) => {
      acc[row.formVersion] = (acc[row.formVersion] || 0) + 1
      return acc
    }, {})
  }
}

const structureKey = (questions) =>
  JSON.stringify(questions.map((q) => [q.id, q.type, q.required, q.label]))

export async function saveForm(draft, confirmSigned) {
  await wait(220)
  const existing = FORMS.find((row) => row.id === draft.id)
  const structural = existing ? structureKey(existing.questions) !== structureKey(draft.questions) : true
  const count = existing ? signatureCount(existing.id) : 0

  if (existing && structural && count > 0 && confirmSigned !== count) {
    fail(409, `${count} people have already signed this form. Confirm to publish a new version.`)
  }

  if (!existing) {
    const form = {
      ...draft,
      id: Math.max(...FORMS.map((row) => row.id)) + 1,
      version: 1,
      versions: [
        { version: 1, label: 'v1', savedAt: new Date().toISOString(), questions: draft.questions }
      ]
    }
    FORMS.push(form)
    return { ...form, signatureCount: 0 }
  }

  existing.title = draft.title
  existing.description = draft.description
  existing.audience = draft.audience
  existing.dueAt = draft.dueAt || null
  if (structural) {
    existing.version += 1
    existing.questions = draft.questions
    existing.versions = [
      ...existing.versions,
      {
        version: existing.version,
        label: `v${existing.version}`,
        savedAt: new Date().toISOString(),
        questions: draft.questions
      }
    ]
  }
  return { ...existing, signatureCount: count }
}

export async function setFormActive(id, active) {
  await wait(120)
  const form = FORMS.find((row) => row.id === Number(id))
  if (!form) fail(404, 'No such form.')
  form.active = active
  return { ...form }
}

export async function deleteForm(id) {
  await wait(120)
  const form = FORMS.find((row) => row.id === Number(id))
  if (!form) fail(404, 'No such form.')
  if (signatureCount(form.id) > 0) {
    fail(409, 'This form has signatures. Archive it instead of deleting it.')
  }
  FORMS.splice(FORMS.indexOf(form), 1)
  return { deleted: true }
}

export async function listSignatures() {
  await wait()
  const roleOrder = { advisor: 0, delegate: 1 }
  return SIGNATURES.map((row) => ({
    ...row,
    formTitle: FORMS.find((form) => form.id === row.formId)?.title || 'Unknown form',
    overdue: isOverdue(FORMS.find((form) => form.id === row.formId) || {})
  })).sort(
    (a, b) =>
      a.school.localeCompare(b.school) ||
      roleOrder[a.role] - roleOrder[b.role] ||
      a.person.localeCompare(b.person)
  )
}

export async function getSignatureDetail(id) {
  await wait()
  const signature = SIGNATURES.find((row) => row.id === Number(id))
  if (!signature) fail(404, 'No such signature.')
  const form = FORMS.find((row) => row.id === signature.formId)
  return {
    signature: { ...signature },
    form: { id: form.id, title: form.title, audience: form.audience, dueAt: form.dueAt },
    // Everything the admin needs to cycle versions, current one included.
    versions: form.versions.map((version) => ({
      ...version,
      isCurrent: version.version === form.version
    }))
  }
}

export async function deleteSignature(id) {
  await wait(160)
  const index = SIGNATURES.findIndex((row) => row.id === Number(id))
  if (index === -1) fail(404, 'No such signature.')
  SIGNATURES.splice(index, 1)
  return { deleted: true }
}

// Stand-in for the `waivers: {signed, total}` field the advisor roster will carry.
export function mockWaiversForCountry(country) {
  const total = FORMS.filter((form) => form.active && audienceMatches(form, 'delegate')).length
  const signed = SIGNATURES.filter(
    (row) => row.role === 'delegate' && row.person.startsWith(`${country} (`)
  ).length
  return { signed, total }
}

export const audienceLabel = (audience) =>
  ({ delegate: 'Delegates', advisor: 'Advisors', both: 'Delegates & advisors' }[audience] || audience)
