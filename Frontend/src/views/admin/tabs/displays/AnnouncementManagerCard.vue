<template>
  <div class="section-card announcement-manager">
    <div class="manager-head">
      <div>
        <h2>Full-screen announcements</h2>
        <p class="section-desc">
          A role-targeted notice that opens over the app until the reader presses
          “Read and Understood”. Each role can have one live announcement at a time.
        </p>
      </div>
      <div class="manager-head-actions">
        <button
          type="button"
          class="am-btn"
          :disabled="loading || editorOpen || previewOpen"
          @click="loadAnnouncements"
        >
          {{ loading ? 'Refreshing…' : 'Refresh' }}
        </button>
        <button
          type="button"
          class="am-btn am-btn-primary"
          :disabled="loading || editorOpen || previewOpen"
          @click="openCreate"
        >
          New announcement
        </button>
      </div>
    </div>

    <p v-if="loading && !announcements.length" class="manager-note" aria-live="polite">
      Loading announcements…
    </p>

    <template v-if="!editorOpen">
      <div v-if="announcements.length" class="announcement-grid">
        <article v-for="item in announcements" :key="item.id" class="announcement-card">
          <div class="card-topline">
            <div class="role-chips">
              <span
                v-for="role in item.roles"
                :key="role"
                class="role-chip"
                :class="role"
              >
                {{ roleLabel(role) }}
              </span>
            </div>
            <span class="revision-label">Revision {{ item.revision }}</span>
          </div>

          <div class="card-content">
            <div v-if="item.image" class="card-thumb">
              <img
                v-if="imageUrls[item.image.id]"
                :src="imageUrls[item.image.id]"
                :alt="item.image.alt"
              />
              <span v-else>Image</span>
            </div>
            <p class="card-body">{{ plainText(item.bodyMarkdown) }}</p>
          </div>

          <div class="card-bottom">
            <span class="updated-at">Updated {{ formatUpdated(item.updatedAt) }}</span>
            <div class="card-actions">
              <button type="button" class="am-btn" @click="openEdit(item)">Edit</button>
              <button type="button" class="am-btn" @click="previewRecord(item)">Preview</button>
              <button type="button" class="am-btn am-btn-danger" @click="withdraw(item)">
                Withdraw
              </button>
            </div>
          </div>
        </article>
      </div>
      <p v-else-if="!loading" class="manager-note">
        No live announcements. New announcements appear here and open immediately for the
        selected roles.
      </p>
    </template>

    <form v-else class="announcement-form" @submit.prevent="saveAnnouncement">
      <div class="form-heading">
        <h3>{{ editingId ? 'Edit announcement' : 'New announcement' }}</h3>
        <button
          type="button"
          class="am-btn"
          :disabled="saving || uploadingImage"
          @click="cancelEdit"
        >
          Cancel
        </button>
      </div>

      <fieldset class="role-picker">
        <legend>Who can see it</legend>
        <div class="role-options">
          <label
            v-for="role in ROLE_OPTIONS"
            :key="role.value"
            class="role-option"
            :class="{ blocked: roleBlockedBy(role.value), selected: draft.roles.includes(role.value) }"
          >
            <input
              v-model="draft.roles"
              type="checkbox"
              :value="role.value"
              :disabled="roleBlockedBy(role.value)"
            />
            <span class="role-option-name">{{ role.label }}</span>
            <span v-if="roleBlockedBy(role.value)" class="role-option-note">
              Already used by another announcement
            </span>
          </label>
        </div>
        <p class="field-hint">
          One live announcement per role. To replace a role's message, edit or withdraw the
          announcement that holds it.
        </p>
      </fieldset>

      <div class="markdown-field">
        <div class="field-topline">
          <label for="announcement-body">Message</label>
          <span class="char-count" :class="{ 'is-near-limit': draft.bodyMarkdown.length > 3800 }">
            {{ draft.bodyMarkdown.length }} / {{ MAX_BODY }}
          </span>
        </div>
        <div class="markdown-toolbar" role="toolbar" aria-label="Message formatting">
          <button
            v-for="control in markdownControls"
            :key="control.label"
            type="button"
            class="toolbar-btn"
            :title="control.title"
            :aria-label="control.title"
            @mousedown.prevent
            @click="control.action"
          >
            {{ control.label }}
          </button>
        </div>
        <div class="editor-grid">
          <textarea
            id="announcement-body"
            ref="bodyEl"
            v-model="draft.bodyMarkdown"
            class="body-input"
            maxlength="4000"
            rows="12"
            placeholder="Write the announcement. Use the toolbar for bold, italic, links, lists and subheadings."
          ></textarea>
          <div class="editor-preview" aria-label="Message preview">
            <div class="preview-label">Preview</div>
            <AnnouncementMarkdown
              v-if="draft.bodyMarkdown.trim()"
              :source="draft.bodyMarkdown"
            />
            <p v-else class="preview-empty">Your message will appear here.</p>
          </div>
        </div>
        <p class="field-hint">
          Markdown only: bold, italic, links, bullet/numbered lists, quotations and
          subheadings. Raw HTML and embedded images are not supported.
        </p>
      </div>

      <div class="image-field">
        <div class="field-topline">
          <span class="field-title">Supporting image <span class="optional">(optional)</span></span>
          <div class="image-actions">
            <button
              v-if="draftImageId"
              type="button"
              class="am-btn"
              :disabled="uploadingImage"
              @click="chooseImage"
            >
              {{ uploadingImage ? 'Uploading…' : 'Replace image' }}
            </button>
            <button
              v-else
              type="button"
              class="am-btn"
              :disabled="uploadingImage"
              @click="chooseImage"
            >
              {{ uploadingImage ? 'Uploading…' : 'Upload image' }}
            </button>
            <button
              v-if="draftImageId"
              type="button"
              class="am-btn am-btn-danger"
              :disabled="uploadingImage"
              @click="removeImage"
            >
              Remove
            </button>
          </div>
        </div>
        <input
          ref="fileInput"
          class="image-input"
          type="file"
          accept="image/jpeg,image/png,image/webp"
          @change="onImageSelected"
        />

        <div v-if="editorHasImage" class="editor-image">
          <img
            v-if="editorImageUrl"
            :src="editorImageUrl"
            :alt="draftImageAlt || 'Announcement image preview'"
          />
          <span v-else>Image unavailable</span>
        </div>

        <label v-if="draftImageId" class="alt-field" for="announcement-image-alt">
          <span>Alt text (required)</span>
          <input
            id="announcement-image-alt"
            v-model="draftImageAlt"
            class="am-input"
            type="text"
            maxlength="200"
            placeholder="Describe what the image shows"
          />
        </label>

        <p class="field-hint">
          Recommended: <strong>1600 × 900 px (16:9)</strong>, JPEG/PNG/WebP, under 2 MB
          (5 MB maximum). Images are never cropped; other ratios are letterboxed.
        </p>
      </div>

      <div class="form-actions">
        <button
          type="button"
          class="am-btn"
          :disabled="!draft.bodyMarkdown.trim() || uploadingImage"
          @click="previewDraft"
        >
          Preview
        </button>
        <button
          type="submit"
          class="am-btn am-btn-primary"
          :disabled="!canSave"
        >
          {{ saving ? 'Saving…' : editingId ? 'Save changes' : 'Publish announcement' }}
        </button>
      </div>
      <p class="save-warning">
        Saving a change to the message, image, or image alt text shows the announcement again
        for everyone in the targeted roles.
      </p>
    </form>

    <AnnouncementPreviewModal
      v-if="previewOpen"
      :markdown="previewData.markdown"
      :image="previewData.image"
      :image-url="previewData.imageUrl"
      :image-alt="previewData.imageAlt"
      @close="previewOpen = false"
    />
  </div>
</template>

<script setup>
import { computed, nextTick, onActivated, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import apiClient from '@/api/client'
import { useToastStore } from '@/stores/toast'
import AnnouncementMarkdown from '@/components/AnnouncementMarkdown.vue'
import AnnouncementPreviewModal from '@/components/AnnouncementPreviewModal.vue'
import { isSafeAnnouncementUrl } from '@/utils/announcementMarkdown'

const ROLE_OPTIONS = [
  { value: 'delegate', label: 'Delegate' },
  { value: 'advisor', label: 'Advisor' },
  { value: 'chair', label: 'Chair' }
]
const MAX_BODY = 4000
const MAX_IMAGE_BYTES = 5 * 1024 * 1024
const ALLOWED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp']

const toastStore = useToastStore()
const announcements = ref([])
const loading = ref(false)
const loaded = ref(false)
const editorOpen = ref(false)
const editingId = ref(null)
const expectedRevision = ref(null)
const saving = ref(false)
const uploadingImage = ref(false)
const draftImageId = ref(null)
const draftImageAlt = ref('')
const localImageUrl = ref(null)
const imageUrls = ref({})
const fileInput = ref(null)
const bodyEl = ref(null)
const previewOpen = ref(false)

const draft = reactive({ roles: [], bodyMarkdown: '' })
const previewData = reactive({ markdown: '', image: null, imageUrl: null, imageAlt: '' })

let loadRequestId = 0
let firstActivation = true

const roleLabel = (value) => ROLE_OPTIONS.find((role) => role.value === value)?.label || value
const revokeUrl = (url) => {
  if (url) URL.revokeObjectURL(url)
}
const clearLocalImage = () => {
  revokeUrl(localImageUrl.value)
  localImageUrl.value = null
}
const clearImageUrls = () => {
  Object.values(imageUrls.value).forEach(revokeUrl)
  imageUrls.value = {}
}

const roleBlockedBy = (role) =>
  announcements.value.some(
    (item) => item.id !== editingId.value && item.roles.includes(role)
  )

const editorHasImage = computed(() => Boolean(draftImageId.value))
const editorImageUrl = computed(() =>
  localImageUrl.value || (draftImageId.value ? imageUrls.value[draftImageId.value] : null)
)

const canSave = computed(
  () =>
    !saving.value &&
    !uploadingImage.value &&
    draft.roles.length > 0 &&
    Boolean(draft.bodyMarkdown.trim()) &&
    (!draftImageId.value || Boolean(draftImageAlt.value.trim()))
)

const plainText = (value = '') =>
  value
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/^[#>\s]*[-*+]\s+/gm, '')
    .replace(/[*_`]/g, '')
    .replace(/^#+\s+/gm, '')
    .replace(/\s+/g, ' ')
    .trim()

const formatUpdated = (value) => {
  if (!value) return 'just now'
  const date = new Date(value.endsWith('Z') ? value : `${value}Z`)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString()
}

const loadImages = async (items, requestId) => {
  const urls = {}
  await Promise.all(
    items
      .filter((item) => item.image)
      .map(async (item) => {
        try {
          const response = await apiClient.get(`/announcements/${item.id}/image`, {
            responseType: 'blob',
            suppressErrorToast: true
          })
          if (requestId !== loadRequestId) return
          urls[item.image.id] = URL.createObjectURL(response.data)
        } catch {
          // The announcement still works without its image preview.
        }
      })
  )
  return urls
}

const loadAnnouncements = async () => {
  const requestId = ++loadRequestId
  loading.value = true
  try {
    const response = await apiClient.get('/announcements/current')
    if (requestId !== loadRequestId) return
    const items = response.data.announcements || []
    const urls = await loadImages(items, requestId)
    if (requestId !== loadRequestId) {
      Object.values(urls).forEach(revokeUrl)
      return
    }
    clearImageUrls()
    announcements.value = items
    imageUrls.value = urls
    loaded.value = true
  } catch {
    // The global interceptor has reported the failure.
  } finally {
    if (requestId === loadRequestId) loading.value = false
  }
}

const openCreate = () => {
  editingId.value = null
  expectedRevision.value = null
  draft.roles = []
  draft.bodyMarkdown = ''
  draftImageId.value = null
  draftImageAlt.value = ''
  clearLocalImage()
  editorOpen.value = true
  nextTick(() => bodyEl.value?.focus())
}

const openEdit = (item) => {
  editingId.value = item.id
  expectedRevision.value = item.revision
  draft.roles = [...item.roles]
  draft.bodyMarkdown = item.bodyMarkdown
  draftImageId.value = item.image?.id || null
  draftImageAlt.value = item.image?.alt || ''
  clearLocalImage()
  editorOpen.value = true
  nextTick(() => bodyEl.value?.focus())
}

const cancelEdit = () => {
  editorOpen.value = false
  editingId.value = null
  expectedRevision.value = null
  draft.roles = []
  draft.bodyMarkdown = ''
  draftImageId.value = null
  draftImageAlt.value = ''
  clearLocalImage()
  if (fileInput.value) fileInput.value.value = ''
}

const chooseImage = () => fileInput.value?.click()

const onImageSelected = async (event) => {
  const file = event.target.files?.[0]
  if (fileInput.value) fileInput.value.value = ''
  if (!file) return
  if (!ALLOWED_IMAGE_TYPES.includes(file.type)) {
    toastStore.showToast('Choose a JPEG, PNG, or WebP image.', 'error')
    return
  }
  if (file.size > MAX_IMAGE_BYTES) {
    toastStore.showToast('The image is larger than 5 MB.', 'error')
    return
  }

  uploadingImage.value = true
  try {
    const formData = new FormData()
    formData.append('image', file)
    const response = await apiClient.post('/admin/announcements/images', formData)
    clearLocalImage()
    localImageUrl.value = URL.createObjectURL(file)
    draftImageId.value = response.data.id
    draftImageAlt.value = ''
    toastStore.showToast('Image uploaded. Add alt text and save the announcement.', 'success')
  } catch {
    // The global interceptor has reported the failure.
  } finally {
    uploadingImage.value = false
  }
}

const removeImage = () => {
  draftImageId.value = null
  draftImageAlt.value = ''
  clearLocalImage()
  if (fileInput.value) fileInput.value.value = ''
}

const focusBodyWithSelection = (start, end) => {
  nextTick(() => {
    const el = bodyEl.value
    if (!el) return
    el.focus()
    el.setSelectionRange(start, end)
  })
}

const wrapSelection = (before, after, placeholder) => {
  const el = bodyEl.value
  if (!el) return
  const start = el.selectionStart
  const end = el.selectionEnd
  const selected = el.value.slice(start, end) || placeholder
  draft.bodyMarkdown = `${el.value.slice(0, start)}${before}${selected}${after}${el.value.slice(end)}`
  focusBodyWithSelection(start + before.length, start + before.length + selected.length)
}

const prefixSelectedLines = (prefix) => {
  const el = bodyEl.value
  if (!el) return
  const start = el.selectionStart
  const end = el.selectionEnd
  const value = el.value
  const lineStart = value.lastIndexOf('\n', start - 1) + 1
  const nextBreak = value.indexOf('\n', end)
  const lineEnd = nextBreak === -1 ? value.length : nextBreak
  const block = value.slice(lineStart, lineEnd)
  const changed = block
    .split('\n')
    .map((line) => (line.trim() ? `${prefix}${line}` : line))
    .join('\n')
  draft.bodyMarkdown = `${value.slice(0, lineStart)}${changed}${value.slice(lineEnd)}`
  focusBodyWithSelection(lineStart + prefix.length, lineStart + changed.length)
}

const insertLink = () => {
  const el = bodyEl.value
  if (!el) return
  const start = el.selectionStart
  const end = el.selectionEnd
  const label = el.value.slice(start, end) || 'link text'
  const typed = window.prompt('Link URL (https://..., mailto:..., or /site/path)', 'https://')
  if (!typed) return
  const url = typed.trim()
  if (!isSafeAnnouncementUrl(url)) {
    toastStore.showToast('Use an http(s) address, mailto address, or site path for the link.', 'error')
    return
  }
  const inserted = `[${label}](${url})`
  draft.bodyMarkdown = `${el.value.slice(0, start)}${inserted}${el.value.slice(end)}`
  focusBodyWithSelection(start + 1, start + 1 + label.length)
}

const markdownControls = [
  { label: 'B', title: 'Bold', action: () => wrapSelection('**', '**', 'bold text') },
  { label: 'I', title: 'Italic', action: () => wrapSelection('*', '*', 'italic text') },
  { label: 'Link', title: 'Insert link', action: insertLink },
  { label: 'H', title: 'Subheading', action: () => prefixSelectedLines('### ') },
  { label: '• List', title: 'Bullet list', action: () => prefixSelectedLines('- ') },
  { label: '1. List', title: 'Numbered list', action: () => prefixSelectedLines('1. ') }
]

const previewDraft = () => {
  previewData.markdown = draft.bodyMarkdown
  previewData.image = draftImageId.value ? { id: draftImageId.value, alt: draftImageAlt.value } : null
  previewData.imageUrl = editorImageUrl.value
  previewData.imageAlt = draftImageAlt.value
  previewOpen.value = true
}

const previewRecord = (item) => {
  previewData.markdown = item.bodyMarkdown
  previewData.image = item.image
  previewData.imageUrl = item.image ? imageUrls.value[item.image.id] || null : null
  previewData.imageAlt = item.image?.alt || ''
  previewOpen.value = true
}

const saveAnnouncement = async () => {
  if (!canSave.value) return
  saving.value = true
  try {
    const payload = {
      roles: [...draft.roles],
      bodyMarkdown: draft.bodyMarkdown
    }
    if (draftImageId.value) {
      payload.imageId = draftImageId.value
      payload.imageAlt = draftImageAlt.value.trim()
    }
    if (editingId.value) {
      payload.expectedRevision = expectedRevision.value
      if (!draftImageId.value) payload.imageId = null
      await apiClient.patch(`/admin/announcements/${editingId.value}`, payload)
      toastStore.showToast('Announcement saved.', 'success')
    } else {
      await apiClient.post('/admin/announcements', payload)
      toastStore.showToast('Announcement published.', 'success')
    }
    cancelEdit()
    await loadAnnouncements()
  } catch {
    // The global interceptor has reported the failure; keep the draft open.
  } finally {
    saving.value = false
  }
}

const withdraw = async (item) => {
  const roles = item.roles.map(roleLabel).join(', ')
  if (!window.confirm(`Withdraw this announcement from ${roles}?`)) return
  try {
    await apiClient.delete(`/admin/announcements/${item.id}`)
    toastStore.showToast('Announcement withdrawn.', 'success')
    if (previewOpen.value) previewOpen.value = false
    await loadAnnouncements()
  } catch {
    // The global interceptor has reported the failure.
  }
}

onMounted(loadAnnouncements)

onActivated(() => {
  if (firstActivation) {
    firstActivation = false
    return
  }
  if (loaded.value && !editorOpen.value && !previewOpen.value) loadAnnouncements()
})

onBeforeUnmount(() => {
  loadRequestId += 1
  clearLocalImage()
  clearImageUrls()
})
</script>

<style scoped>
.announcement-manager {
  gap: 20px;
}

.manager-head,
.form-heading,
.field-topline,
.card-topline,
.card-bottom,
.manager-head-actions,
.image-actions,
.form-actions,
.card-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.manager-head h2,
.form-heading h3 {
  margin: 0;
}

.manager-head .section-desc {
  margin-top: 8px;
  max-width: 72ch;
}

.manager-note {
  margin: 0;
  color: #4a5578;
  font-size: 0.95rem;
}

.announcement-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr));
  gap: 14px;
}

.announcement-card {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
  padding: 16px;
  border: 1px solid rgba(3, 4, 94, 0.1);
  border-left: 3px solid #e8c604;
  border-radius: 12px;
  background: #ffffff;
  box-shadow: 0 16px 34px -30px rgba(3, 4, 94, 0.5);
}

.role-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.role-chip {
  display: inline-block;
  padding: 3px 9px;
  border-radius: 999px;
  border: 1px solid rgba(3, 4, 94, 0.12);
  background: #f5fafd;
  color: #334173;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.07em;
  text-transform: uppercase;
}

.role-chip.delegate {
  background: #dcfce7;
  color: #166534;
  border-color: rgba(22, 163, 74, 0.25);
}

.role-chip.advisor {
  background: #e0f2fe;
  color: #075985;
  border-color: rgba(3, 105, 161, 0.22);
}

.role-chip.chair {
  background: rgba(0, 157, 219, 0.13);
  color: #004e75;
  border-color: rgba(0, 157, 219, 0.3);
}

.revision-label,
.updated-at {
  color: #5b6b7d;
  font-size: 0.8rem;
}

.card-content {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  min-width: 0;
}

.card-thumb {
  flex: none;
  display: grid;
  place-items: center;
  width: 108px;
  aspect-ratio: 16 / 9;
  overflow: hidden;
  border: 1px solid rgba(3, 4, 94, 0.09);
  border-radius: 8px;
  background: #f4f7fb;
  color: #63708c;
  font-size: 0.75rem;
}

.card-thumb img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.card-body {
  margin: 0;
  color: #03045e;
  font-size: 0.94rem;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

.card-bottom {
  margin-top: auto;
  padding-top: 12px;
  border-top: 1px solid rgba(3, 4, 94, 0.07);
}

.card-actions {
  justify-content: flex-end;
}

.am-btn {
  padding: 7px 13px;
  border: 1px solid rgba(3, 4, 94, 0.22);
  border-radius: 8px;
  background: #ffffff;
  color: #03045e;
  font: inherit;
  font-size: 0.86rem;
  font-weight: 600;
  line-height: 1.2;
  cursor: pointer;
  transition: background-color 0.2s ease, border-color 0.2s ease, color 0.2s ease;
}

.am-btn:hover:not(:disabled) {
  border-color: #009ddb;
  background: #f5fafd;
}

.am-btn:focus-visible,
.toolbar-btn:focus-visible {
  outline: 2px solid #009ddb;
  outline-offset: 2px;
}

.am-btn:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.am-btn-primary {
  border-color: #03045e;
  background: #03045e;
  color: #ffffff;
}

.am-btn-primary:hover:not(:disabled) {
  border-color: #071f7a;
  background: #071f7a;
}

.am-btn-danger {
  border-color: rgba(180, 35, 24, 0.35);
  color: #b42318;
}

.am-btn-danger:hover:not(:disabled) {
  border-color: #b42318;
  background: #fef2f2;
}

.announcement-form {
  display: flex;
  flex-direction: column;
  gap: 18px;
  min-width: 0;
}

.role-picker {
  margin: 0;
  padding: 0;
  border: 0;
  min-width: 0;
}

.role-picker legend,
.field-topline,
.alt-field > span {
  padding: 0;
  color: #03045e;
  font-size: 0.86rem;
  font-weight: 700;
}

.role-options {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 10px;
}

.role-option {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 12px;
  border: 1px solid rgba(3, 4, 94, 0.14);
  border-radius: 9px;
  background: #ffffff;
  cursor: pointer;
}

.role-option.selected {
  border-color: rgba(0, 157, 219, 0.55);
  background: #f2f9fe;
}

.role-option.blocked {
  cursor: not-allowed;
  opacity: 0.65;
}

.role-option input {
  accent-color: #03045e;
}

.role-option-name {
  font-weight: 600;
}

.role-option-note {
  color: #5b6b7d;
  font-size: 0.75rem;
}

.field-hint {
  margin: 8px 0 0;
  color: #5b6b7d;
  font-size: 0.82rem;
  line-height: 1.5;
}

.markdown-field {
  min-width: 0;
}

.char-count {
  color: #63708c;
  font-size: 0.8rem;
  font-variant-numeric: tabular-nums;
}

.char-count.is-near-limit {
  color: #b42318;
  font-weight: 700;
}

.markdown-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin: 9px 0;
  padding: 7px;
  border: 1px solid rgba(3, 4, 94, 0.1);
  border-radius: 9px 9px 0 0;
  background: #f7fafd;
}

.toolbar-btn {
  min-width: 32px;
  padding: 5px 9px;
  border: 1px solid transparent;
  border-radius: 6px;
  background: transparent;
  color: #334173;
  font: inherit;
  font-size: 0.82rem;
  font-weight: 700;
  cursor: pointer;
}

.toolbar-btn:hover {
  border-color: rgba(0, 157, 219, 0.35);
  background: #ffffff;
  color: #03045e;
}

.toolbar-btn:first-child {
  font-family: Georgia, serif;
}

.editor-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 12px;
}

.body-input,
.am-input {
  box-sizing: border-box;
  width: 100%;
  border: 1px solid rgba(3, 4, 94, 0.15);
  border-radius: 0 0 8px 8px;
  padding: 11px 12px;
  background: #ffffff;
  color: #03045e;
  font: inherit;
  font-size: 0.95rem;
  line-height: 1.6;
}

.body-input {
  display: block;
  min-height: 230px;
  resize: vertical;
}

.body-input:focus,
.am-input:focus {
  outline: 2px solid rgba(0, 157, 219, 0.55);
  outline-offset: 1px;
  border-color: #009ddb;
}

.editor-preview {
  min-width: 0;
  max-height: 330px;
  overflow-y: auto;
  padding: 12px 14px 16px;
  border: 1px solid rgba(3, 4, 94, 0.1);
  border-radius: 8px;
  background: #fffdf6;
}

.preview-label {
  margin-bottom: 10px;
  color: #63708c;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.preview-empty {
  margin: 0;
  color: #63708c;
  font-size: 0.9rem;
}

.image-field {
  padding: 14px;
  border: 1px solid #e8f0f7;
  border-radius: 9px;
  background: #fbfdff;
}

.field-title {
  font-size: 0.86rem;
  font-weight: 700;
}

.optional {
  color: #63708c;
  font-weight: 400;
}

.image-input {
  display: none;
}

.editor-image {
  display: grid;
  place-items: center;
  width: 100%;
  aspect-ratio: 16 / 9;
  margin-top: 12px;
  overflow: hidden;
  border: 1px dashed #cfe0ee;
  border-radius: 8px;
  background: #f4f7fb;
  color: #63708c;
  font-size: 0.85rem;
}

.editor-image img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.alt-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 12px;
}

.alt-field .am-input {
  border-radius: 7px;
}

.form-actions {
  justify-content: flex-end;
}

.save-warning {
  margin: -8px 0 0;
  color: #7a5c00;
  font-size: 0.82rem;
  line-height: 1.5;
  text-align: right;
}

@media (max-width: 900px) {
  .editor-grid {
    grid-template-columns: 1fr;
  }

  .body-input {
    min-height: 190px;
  }

  .editor-preview {
    max-height: 280px;
  }
}

@media (max-width: 600px) {
  .announcement-manager {
    padding: 14px !important;
  }

  .manager-head-actions,
  .card-actions,
  .form-actions,
  .image-actions {
    width: 100%;
    justify-content: flex-start;
  }

  .card-content {
    flex-direction: column;
  }

  .card-thumb {
    width: 100%;
  }

  .card-actions .am-btn {
    flex: 1 1 auto;
  }

  .form-actions .am-btn {
    flex: 1 1 auto;
  }

  .save-warning {
    text-align: left;
  }
}
</style>
