<template>
  <button
    type="button"
    class="screensaver-launcher"
    :class="{ 'is-floating': floating }"
    aria-label="Open screensaver"
    aria-haspopup="dialog"
    :aria-expanded="screensaver.isOpen"
    title="Open screensaver"
    @click="screensaver.open()"
  >
    <svg
      viewBox="0 0 24 24"
      width="18"
      height="18"
      fill="none"
      stroke="currentColor"
      stroke-width="1.6"
      stroke-linecap="round"
      stroke-linejoin="round"
      aria-hidden="true"
    >
      <path d="M15 3.5 16.4 7 20 8.4l-3.6 1.4L15 13.4l-1.4-3.6L10 8.4l3.6-1.4z" />
      <path d="M3.5 20.5 8 16" />
      <path d="M4 13.5 6.5 11" />
      <path d="M10.5 20 13 17.5" />
    </svg>
  </button>
</template>

<script setup>
import { useScreensaverStore } from '@/stores/screensaver'

defineProps({
  // Standalone public pages have no topbar to sit in.
  floating: { type: Boolean, default: false }
})

const screensaver = useScreensaverStore()
</script>

<style scoped>
.screensaver-launcher {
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

.screensaver-launcher:hover {
  background: #03045e;
  border-color: #03045e;
  color: #e8c604;
  transform: translateY(-1px);
}

.screensaver-launcher:active {
  transform: translateY(0);
}

.screensaver-launcher:focus-visible {
  outline: 2px solid #009ddb;
  outline-offset: 2px;
}

.screensaver-launcher.is-floating {
  position: fixed;
  top: 18px;
  right: 18px;
  z-index: 200;
  background: rgba(255, 255, 255, 0.78);
  box-shadow: 0 8px 24px rgba(3, 4, 94, 0.12);
  -webkit-backdrop-filter: blur(12px);
  backdrop-filter: blur(12px);
}
</style>
