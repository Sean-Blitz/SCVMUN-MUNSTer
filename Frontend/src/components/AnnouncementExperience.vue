<template>
  <Teleport to="body">
    <AnnouncementBell v-if="showTopBell" top-layer />
  </Teleport>
  <AnnouncementOverlay />
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import AnnouncementBell from './AnnouncementBell.vue'
import AnnouncementOverlay from './AnnouncementOverlay.vue'
import { useAnnouncementsStore, ANNOUNCEMENT_ROLES } from '@/stores/announcements'
import { useAuthStore } from '@/stores/auth'
import { useScreensaverStore } from '@/stores/screensaver'

const auth = useAuthStore()
const announcements = useAnnouncementsStore()
const screensaver = useScreensaverStore()
const route = useRoute()

const canReceive = () =>
  auth.isLoggedIn && ANNOUNCEMENT_ROLES.includes(auth.userRole)

const showTopBell = computed(
  () =>
    announcements.hasMessage &&
    (announcements.panelOpen || screensaver.isOpen)
)

const refreshIfEligible = () => {
  if (canReceive()) announcements.refresh()
}

const onFocus = () => refreshIfEligible()
const onVisibilityChange = () => {
  if (document.visibilityState === 'visible') refreshIfEligible()
}

let timer = null

watch(
  () => [auth.isLoggedIn, auth.userRole],
  ([loggedIn, role]) => {
    if (!loggedIn || !ANNOUNCEMENT_ROLES.includes(role)) {
      announcements.clear()
      return
    }
    announcements.clear()
    announcements.refresh()
  }
)

watch(
  () => route.fullPath,
  () => refreshIfEligible()
)

watch(
  () => announcements.panelOpen,
  (open) => {
    if (open) screensaver.close()
  },
  { immediate: true }
)

onMounted(() => {
  refreshIfEligible()
  window.addEventListener('focus', onFocus)
  document.addEventListener('visibilitychange', onVisibilityChange)
  timer = window.setInterval(() => {
    if (document.visibilityState === 'visible') refreshIfEligible()
  }, 60_000)
})

onBeforeUnmount(() => {
  window.removeEventListener('focus', onFocus)
  document.removeEventListener('visibilitychange', onVisibilityChange)
  if (timer) window.clearInterval(timer)
  announcements.clear()
})
</script>
