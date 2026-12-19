<template>
  <!-- Global Toast Notification Container -->
  <div class="toast-container">
    <div
      v-for="toast in toastStore.toasts"
      :key="toast.id"
      :class="['toast-banner', toast.type]"
    >
      <span>{{ toast.message }}</span>
      <button @click="toastStore.removeToast(toast.id)">✕</button>
    </div>
  </div>

  <router-view />

  <!-- Public pages have no topbar of their own, so the launcher floats here. Protected
       pages place the same button inside their topbar, and so does a public page that
       draws its own header (meta.hideFloatingScreensaver). -->
  <ScreensaverButton
    v-if="!route.meta.requiresAuth && !route.meta.hideFloatingScreensaver"
    floating
  />
  <ScreensaverOverlay v-if="screensaver.isOpen" />
</template>

<script setup>
import { defineAsyncComponent } from 'vue'
import { useRoute } from 'vue-router'
import { useToastStore } from './stores/toast'
import { useScreensaverStore } from './stores/screensaver'
import ScreensaverButton from './components/ScreensaverButton.vue'

// The screensaver is optional, so its canvas and CSS only load when it is opened.
const ScreensaverOverlay = defineAsyncComponent(() => import('./components/ScreensaverOverlay.vue'))

const toastStore = useToastStore()
const screensaver = useScreensaverStore()
const route = useRoute()
</script>

<style>
body {
  margin: 0;
  background-color: #ffffff;
}

.toast-container {
  position: fixed;
  top: 20px;
  right: 20px;
  z-index: 9999;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.toast-banner {
  min-width: 280px;
  padding: 12px 16px;
  border-radius: 6px;
  color: #fff;
  font-family: var(--font-theme);
  font-size: 1rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
  box-shadow: 0 4px 12px rgba(0, 0, 126, 0.15);
}

.toast-banner.error {
  background-color: #dc2626;
}

.toast-banner.success {
  background-color: #15803d;
}

.toast-banner button {
  background: transparent;
  border: none;
  color: #fff;
  cursor: pointer;
  font-weight: bold;
  margin-left: 12px;
}
</style>
