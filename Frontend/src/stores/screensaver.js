import { defineStore } from 'pinia'
import { ref } from 'vue'

// The starfield is an optional overlay, not a page. Keeping the state in one store lets
// the launcher in any topbar open the same full-screen view without changing route.
export const useScreensaverStore = defineStore('screensaver', () => {
  const isOpen = ref(false)

  const open = () => { isOpen.value = true }
  const close = () => { isOpen.value = false }

  return { isOpen, open, close }
})
