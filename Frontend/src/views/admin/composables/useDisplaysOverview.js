import { ref } from 'vue'
import apiClient from '@/api/client'
import { toLocalInput } from '../utils/datetime'

/**
 * The single read model for the Admin -> Displays tab.
 *
 * Every card used to load its own data, and the checklist progress card additionally fanned
 * out one request per school. On a conference-sized school list that burst tripped nginx's
 * per-IP rate limit. The whole tab is now fetched with one `GET /admin/displays`; this module
 * owns that snapshot, the in-flight promise that de-duplicates concurrent refreshes, and the
 * draft flags that stop a refresh from overwriting a half-filled form.
 */

// Snapshot data.
const broadcasts = ref([])
const loginLinks = ref([])
const committees = ref([])
const checklistItems = ref([])
const schoolChecklists = ref([])
const timelineEvents = ref([])

// Load state. `loaded` distinguishes the initial fill from a later refresh so cards can keep
// showing the old snapshot while a refresh is in flight.
const loading = ref(false)
const loaded = ref(false)

// Draft guards. Kept here (rather than in the feature composables) because the loader is the
// one place that must decide whether applying a section would discard unsaved edits.
const checklistDirty = ref(false)
const timelineDirty = ref(false)
const loginLinksDirty = ref(false)

let inFlight = null

const mapChecklistItems = (items = []) =>
  items.map((item) => ({ id: item.id, label: item.label }))

const mapSchoolChecklists = (rows = []) =>
  rows.map((row) => ({
    school_id: row.school_id,
    school_name: row.school_name,
    items: (row.items || []).map((item) => ({
      id: item.id,
      label: item.label,
      completed: Boolean(item.completed)
    }))
  }))

const mapLoginLinks = (links = []) =>
  links.map((link) => ({
    id: link.id,
    label: link.label,
    url: link.url,
    position: link.position
  }))

const mapTimelineEvents = (events = []) =>
  events.map((event) => ({
    id: event.id,
    phase: event.phase,
    label: event.label,
    starts_at: toLocalInput(event.starts_at),
    pinned: Boolean(event.pinned)
  }))

const applySnapshot = (
  data,
  { forceChecklist = false, forceTimeline = false, forceLoginLinks = false } = {}
) => {
  // Broadcasts, committees and the progress summary have no local draft of their own, so
  // they are always replaced as a set.
  broadcasts.value = data.broadcasts || []
  if (forceLoginLinks || !loginLinksDirty.value) {
    loginLinks.value = mapLoginLinks(data.loginLinks)
    if (forceLoginLinks) loginLinksDirty.value = false
  }
  committees.value = data.committees || []
  schoolChecklists.value = mapSchoolChecklists(data.schoolChecklists)

  // The labels and timeline are editable forms: never replace a dirty draft.
  if (forceChecklist || !checklistDirty.value) {
    checklistItems.value = mapChecklistItems(data.checklist?.items)
    if (forceChecklist) checklistDirty.value = false
  }
  if (forceTimeline || !timelineDirty.value) {
    timelineEvents.value = mapTimelineEvents(data.timeline?.events)
    if (forceTimeline) timelineDirty.value = false
  }
}

const loadDisplays = ({
  forceChecklist = false,
  forceTimeline = false,
  forceLoginLinks = false
} = {}) => {
  // Several cards can ask to refresh at once (and an explicit Reload can overlap a pending
  // activation refresh); share the one request.
  if (inFlight) return inFlight

  loading.value = true
  inFlight = apiClient
    .get('/admin/displays')
    .then((response) => {
      applySnapshot(response.data, { forceChecklist, forceTimeline, forceLoginLinks })
      loaded.value = true
      return response.data
    })
    .catch(() => {
      // The global interceptor has already toasted the error. Keep the last snapshot (or the
      // empty initial state) instead of clearing the cards.
    })
    .finally(() => {
      loading.value = false
      inFlight = null
    })

  return inFlight
}

export function useDisplaysOverview() {
  return {
    // snapshot
    broadcasts,
    loginLinks,
    committees,
    checklistItems,
    schoolChecklists,
    timelineEvents,
    // load state
    loading,
    loaded,
    // draft guards
    checklistDirty,
    timelineDirty,
    loginLinksDirty,
    // actions
    loadDisplays
  }
}
