import { computed, ref, watch } from 'vue'
import apiClient from '@/api/client'
import { useToastStore } from '@/stores/toast'
import { useDisplaysOverview } from './useDisplaysOverview'

/**
 * The conference-wide action checklist and its per-school ticks, shared by the two cards that
 * own them.
 *
 * They are one composable because they are one feature seen from two angles: the left card
 * edits the shared labels, the right card ticks them off for one school. Saving the labels
 * changes the ids the ticks point at, so the progress card has to be re-read afterwards - it
 * is the same `loadDisplays` either way, which is why this state is module-level rather than
 * split across props.
 *
 * The school list and all progress now arrive in the tab's single overview request. There is
 * no per-school fan-out: selecting a school reads the entry already in memory.
 */

const {
  checklistItems,
  checklistDirty,
  schoolChecklists,
  loading,
  loaded,
  loadDisplays
} = useDisplaysOverview()

const savingChecklist = ref(false)
const maxChecklistItems = 20 // mirrors MAX_CHECKLIST_ITEMS in admin.py

// A later refresh should keep the loaded view in place; only the initial fill shows the
// loading copy. The actual request is owned by useDisplaysOverview.
const loadingChecklist = computed(() => loading.value && !loaded.value)

const progressSchoolId = ref(null)
// The school the tick draft belongs to, so a cancelled switch can put the picker back.
const savedProgressSchoolId = ref(null)
const progressItems = ref([])
const savingProgress = ref(false)
const progressDirty = ref(false)

const progressDone = computed(
  () => progressItems.value.filter((item) => item.completed).length
)

// The picker and the all-schools summary both derive from the batch checklist response.
const schools = computed(() =>
  schoolChecklists.value.map((entry) => ({
    id: entry.school_id,
    name: entry.school_name
  }))
)

// Every school's tick count, for the "all schools" summary.
const allProgress = computed(() => {
  const next = {}
  schoolChecklists.value.forEach((entry) => {
    const items = entry.items || []
    next[entry.school_id] = {
      done: items.filter((item) => item.completed).length,
      total: items.length,
      completedIds: items.filter((item) => item.completed).map((item) => item.id)
    }
  })
  return next
})

const loadingAllProgress = computed(() => loading.value && !loaded.value)

// ---------- Shared labels ----------
const addChecklistItem = () => {
  checklistItems.value.push({ id: null, label: '' }) // id null = a new line
  checklistDirty.value = true
}

const removeChecklistItem = (index) => {
  checklistItems.value.splice(index, 1)
  checklistDirty.value = true
}

const saveChecklist = async () => {
  const toastStore = useToastStore()
  if (checklistItems.value.some((item) => !item.label.trim())) {
    toastStore.showToast('Every checklist line needs a label.', 'error')
    return
  }

  savingChecklist.value = true
  try {
    const response = await apiClient.put('/admin/checklist', {
      items: checklistItems.value.map((item) => ({
        id: item.id,
        label: item.label.trim()
      }))
    })
    checklistItems.value = (response.data.items || []).map((item) => ({
      id: item.id,
      label: item.label
    }))
    checklistDirty.value = false
    toastStore.showToast('The checklist has been saved.', 'success')

    // Line ids may have been added or removed, so re-read the progress views rather than
    // keep ticking (or counting) against a stale list. One request covers every school.
    await loadDisplays()
  } catch (error) {
    // Backend errors pop up via the global toast interceptor
  } finally {
    savingChecklist.value = false
  }
}

// ---------- Per-school ticks ----------
const syncProgressItems = () => {
  if (progressSchoolId.value === null) {
    progressItems.value = []
    savedProgressSchoolId.value = null
    progressDirty.value = false
    return
  }

  const entry = schoolChecklists.value.find(
    (row) => row.school_id === progressSchoolId.value
  )
  progressItems.value = (entry?.items || []).map((item) => ({
    id: item.id,
    label: item.label,
    completed: item.completed
  }))
  savedProgressSchoolId.value = progressSchoolId.value
  progressDirty.value = false
}

// A background refresh keeps a dirty tick draft, but otherwise syncs the editor below the
// summary. This is the in-memory replacement for the old loadProgress() request.
watch(schoolChecklists, () => {
  if (!progressDirty.value) syncProgressItems()
})

// Switching schools throws the tick draft away, so ask first and put the picker back.
// The new school's ticks are already in the overview response.
const onProgressSchoolChange = () => {
  if (progressDirty.value && !window.confirm('Discard your unsaved progress changes?')) {
    progressSchoolId.value = savedProgressSchoolId.value
    return
  }
  syncProgressItems()
}

const saveProgress = async () => {
  const toastStore = useToastStore()
  if (progressSchoolId.value === null) return

  savingProgress.value = true
  try {
    const response = await apiClient.patch(`/admin/schools/${progressSchoolId.value}/checklist`, {
      items: progressItems.value.map((item) => ({
        id: item.id,
        completed: item.completed
      }))
    })
    const updated = response.data
    progressDirty.value = false
    schoolChecklists.value = schoolChecklists.value.map((entry) =>
      entry.school_id === updated.school_id
        ? {
            school_id: updated.school_id,
            school_name: updated.school_name,
            items: (updated.items || []).map((item) => ({
              id: item.id,
              label: item.label,
              completed: Boolean(item.completed)
            }))
          }
        : entry
    )
    syncProgressItems()
    toastStore.showToast('The checklist progress has been saved.', 'success')
  } catch (error) {
    // Backend errors pop up via the global toast interceptor
  } finally {
    savingProgress.value = false
  }
}

// One line, many schools: written server-side in a single transaction so a bad id cannot
// leave the conference half-ticked.
const bulkSaving = ref(false)
const applyToSchools = async (schoolIds, changes) => {
  bulkSaving.value = true
  try {
    const response = await apiClient.patch('/admin/checklist/progress', {
      school_ids: schoolIds,
      items: changes
    })
    // The bulk response only carries counts, so the summary needs one fresh snapshot.
    await loadDisplays()
    return response.data
  } finally {
    bulkSaving.value = false
  }
}

export function useChecklistAdmin() {
  return {
    // shared labels
    checklistItems,
    loadingChecklist,
    savingChecklist,
    checklistDirty,
    maxChecklistItems,
    addChecklistItem,
    removeChecklistItem,
    saveChecklist,
    // per-school progress
    progressSchoolId,
    progressItems,
    savingProgress,
    progressDirty,
    progressDone,
    onProgressSchoolChange,
    saveProgress,
    // every school, for the summary
    schools,
    allProgress,
    loadingAllProgress,
    bulkSaving,
    applyToSchools
  }
}
