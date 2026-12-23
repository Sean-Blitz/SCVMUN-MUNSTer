<template>
  <button
    v-if="visible"
    type="button"
    class="announcement-bell"
    :class="{ 'is-top-layer': topLayer, 'is-locked': store.isRequired, 'is-open': store.panelOpen }"
    :disabled="store.isRequired"
    :aria-label="label"
    aria-haspopup="dialog"
    :aria-expanded="store.isRequired ? undefined : store.panelOpen"
    :title="title"
    :data-announcement-top-bell="topLayer ? '' : null"
    :data-announcement-header-bell="topLayer ? null : ''"
    @click="store.toggleReview()"
  >
    <svg
      viewBox="0 0 24 24"
      width="18"
      height="18"
      :fill="store.panelOpen && !store.isRequired ? 'currentColor' : 'none'"
      stroke="currentColor"
      stroke-width="1.7"
      stroke-linecap="round"
      stroke-linejoin="round"
      aria-hidden="true"
    >
      <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9" />
      <path d="M10 21h4" />
    </svg>
  </button>
</template>

<script setup>
import { computed } from 'vue'
import { useAnnouncementsStore } from '@/stores/announcements'

defineProps({
  topLayer: { type: Boolean, default: false }
})

const store = useAnnouncementsStore()
const visible = computed(() => store.isEligible && store.hasMessage)

const title = computed(() => {
  if (store.isRequired) return 'Read the announcement to enable this button'
  return store.panelOpen ? 'Close announcement' : 'Open announcement'
})

const label = computed(() => title.value)
</script>

<style scoped>
.announcement-bell {
  display: inline-grid;
  place-items: center;
  flex: none;
  width: 32px;
  height: 32px;
  padding: 0;
  border: 1px solid rgba(3, 4, 94, 0.14);
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.65);
  color: #03045e;
  cursor: pointer;
  transition:
    background-color 0.2s ease,
    border-color 0.2s ease,
    color 0.2s ease,
    transform 0.2s ease;
}

.announcement-bell:hover:not(:disabled) {
  background: #03045e;
  border-color: #03045e;
  color: #e8c604;
  transform: translateY(-1px);
}

.announcement-bell:active:not(:disabled) {
  transform: translateY(0);
}

.announcement-bell:focus-visible {
  outline: 2px solid #009ddb;
  outline-offset: 2px;
}

.announcement-bell:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.announcement-bell.is-open {
  border-color: rgba(3, 4, 94, 0.28);
  background: #fff9d7;
}

.announcement-bell.is-top-layer {
  position: fixed;
  top: calc(18px + env(safe-area-inset-top));
  right: calc(18px + env(safe-area-inset-right));
  z-index: 10020;
  background: rgba(255, 255, 255, 0.9);
  box-shadow: 0 8px 24px rgba(3, 4, 94, 0.2);
  -webkit-backdrop-filter: blur(12px);
  backdrop-filter: blur(12px);
}
</style>
