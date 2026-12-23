<template>
  <section
    class="announcement-viewer"
    :class="{ 'is-phone-preview': phonePreview }"
    role="dialog"
    aria-modal="true"
    :aria-labelledby="titleId"
    aria-describedby="announcement-body"
    @click.stop
  >
    <header class="viewer-head">
      <div class="viewer-heading">
        <span class="viewer-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
            <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9" />
            <path d="M10 21h4" />
          </svg>
        </span>
        <h2 :id="titleId" data-announcement-heading tabindex="-1">
          {{ preview ? 'Announcement preview' : 'Announcement' }}
        </h2>
      </div>
      <span v-if="preview" class="preview-pill">Preview</span>
    </header>

    <div id="announcement-body" ref="bodyEl" class="viewer-body">
      <AnnouncementMarkdown :source="markdown" />

      <div v-if="image" class="viewer-image">
        <img
          v-if="imageUrl"
          :src="imageUrl"
          :alt="imageAlt || image.alt || ''"
          class="viewer-image-el"
        />
        <div v-else-if="imageError" class="viewer-image-state">
          The announcement image could not be loaded.
        </div>
        <div v-else class="viewer-image-state" aria-hidden="true">
          {{ imageLoading ? 'Loading image…' : '' }}
        </div>
      </div>
    </div>

    <footer class="viewer-foot">
      <p v-if="error" class="viewer-error" role="alert">{{ error }}</p>
      <button
        type="button"
        class="viewer-action"
        :disabled="busy"
        @click="$emit('action')"
      >
        {{ busy ? 'Saving…' : actionLabel }}
      </button>
    </footer>
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'
import AnnouncementMarkdown from './AnnouncementMarkdown.vue'

const props = defineProps({
  titleId: { type: String, default: 'announcement-viewer-title' },
  markdown: { type: String, default: '' },
  image: { type: Object, default: null },
  imageUrl: { type: String, default: null },
  imageAlt: { type: String, default: '' },
  imageLoading: { type: Boolean, default: false },
  imageError: { type: Boolean, default: false },
  mode: { type: String, default: 'required' }, // required | review | preview
  busy: { type: Boolean, default: false },
  error: { type: String, default: '' },
  phonePreview: { type: Boolean, default: false }
})

defineEmits(['action'])

const bodyEl = ref(null)
const preview = computed(() => props.mode === 'preview')
const actionLabel = computed(() =>
  preview.value ? 'Close preview' : 'Read and Understood'
)

const scrollToTop = () => {
  if (bodyEl.value) bodyEl.value.scrollTop = 0
}

defineExpose({ scrollToTop })
</script>

<style scoped>
.announcement-viewer {
  width: min(720px, calc(100vw - 48px));
  max-height: min(86dvh, 760px);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid rgba(3, 4, 94, 0.12);
  border-top: 3px solid #e8c604;
  border-radius: 18px;
  background: linear-gradient(180deg, #ffffff 0%, #fffdf6 100%);
  color: #03045e;
  box-shadow:
    0 2px 4px rgba(3, 4, 94, 0.08),
    0 40px 90px -32px rgba(3, 4, 94, 0.65);
  font-family: var(--font-theme);
}

.viewer-head {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 20px 30px 16px;
  border-bottom: 1px solid rgba(3, 4, 94, 0.08);
}

.viewer-heading {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.viewer-icon {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  flex: none;
  border: 1px solid rgba(232, 198, 4, 0.8);
  border-radius: 10px;
  background: #fff9d7;
  color: #03045e;
}

.viewer-heading h2 {
  margin: 0;
  font-size: 1.1rem;
  letter-spacing: 0.07em;
  text-transform: uppercase;
}

.viewer-heading h2:focus {
  outline: none;
}

.preview-pill {
  flex: none;
  padding: 3px 9px;
  border-radius: 999px;
  background: rgba(3, 4, 94, 0.08);
  color: #4a5578;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.viewer-body {
  min-height: 0;
  flex: 1;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 22px 30px 24px;
  -webkit-overflow-scrolling: touch;
}

.viewer-image {
  width: 100%;
  aspect-ratio: 16 / 9;
  margin-top: 22px;
  display: grid;
  place-items: center;
  overflow: hidden;
  border: 1px solid rgba(3, 4, 94, 0.08);
  border-radius: 12px;
  background: #f4f7fb;
}

.viewer-image-el {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.viewer-image-state {
  padding: 18px;
  color: #63708c;
  font-size: 0.9rem;
  text-align: center;
}

.viewer-foot {
  flex: none;
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 16px 30px 22px;
  border-top: 1px solid rgba(3, 4, 94, 0.08);
  background: rgba(255, 253, 246, 0.92);
}

.viewer-error {
  margin: 0;
  color: #b42318;
  font-size: 0.88rem;
  line-height: 1.45;
  text-align: center;
}

.viewer-action {
  width: 100%;
  min-height: 48px;
  padding: 11px 22px;
  border: 1px solid #03045e;
  border-radius: 10px;
  background: #03045e;
  color: #ffffff;
  font: inherit;
  font-weight: 700;
  letter-spacing: 0.02em;
  cursor: pointer;
  transition: background-color 0.2s ease, transform 0.2s ease;
}

.viewer-action:hover:not(:disabled) {
  background: #071f7a;
  transform: translateY(-1px);
}

.viewer-action:focus-visible {
  outline: 2px solid #009ddb;
  outline-offset: 3px;
}

.viewer-action:disabled {
  cursor: wait;
  opacity: 0.72;
}

.announcement-viewer.is-phone-preview {
  width: min(390px, calc(100vw - 24px));
  max-height: min(82dvh, 760px);
}

.announcement-viewer.is-phone-preview .viewer-head {
  padding: 16px 18px 13px;
}

.announcement-viewer.is-phone-preview .viewer-body {
  padding: 18px 18px 20px;
}

.announcement-viewer.is-phone-preview .viewer-foot {
  padding: 13px 18px 16px;
}

@media (max-width: 600px) {
  .announcement-viewer {
    width: calc(100vw - 24px);
    max-height: calc(100dvh - 24px - env(safe-area-inset-top) - env(safe-area-inset-bottom));
    border-radius: 16px;
  }

  .viewer-head {
    padding: 16px 18px 13px;
  }

  .viewer-body {
    padding: 18px 18px 20px;
  }

  .viewer-foot {
    padding: 13px 18px calc(16px + env(safe-area-inset-bottom));
  }

  .viewer-action {
    width: 100%;
    min-height: 50px;
  }
}

@media (max-height: 560px) {
  .announcement-viewer {
    max-height: calc(100dvh - 16px);
  }

  .viewer-head {
    padding-top: 12px;
    padding-bottom: 10px;
  }

  .viewer-body {
    padding-top: 14px;
    padding-bottom: 16px;
  }

  .viewer-foot {
    padding-top: 10px;
    padding-bottom: 12px;
  }
}
</style>
