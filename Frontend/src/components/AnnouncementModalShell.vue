<template>
  <Teleport to="body">
    <div class="announcement-modal-layer">
      <div class="announcement-modal-backdrop" aria-hidden="true"></div>
      <div class="announcement-modal-position">
        <div ref="hostEl" class="announcement-modal-host">
          <slot />
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  // The live required presentation must not close on Escape. Admin preview may.
  closeOnEscape: { type: Boolean, default: false },
  // Changing this (for example when a revision arrives) focuses the new heading.
  focusKey: { type: [String, Number], default: null }
})

const emit = defineEmits(['close'])
const hostEl = ref(null)
let previousFocus = null

const focusables = () => {
  const host = hostEl.value
  if (!host) return []
  const inside = [...host.querySelectorAll(
    'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'
  )].filter((element) => element.getClientRects().length > 0)
  const topBell = document.querySelector('[data-announcement-top-bell]:not([disabled])')
  if (topBell && !inside.includes(topBell)) inside.push(topBell)
  return inside
}

const focusHeading = () => {
  const heading = hostEl.value?.querySelector('[data-announcement-heading]')
  if (heading) heading.focus({ preventScroll: true })
}

const onKeydown = (event) => {
  if (event.key === 'Escape' && props.closeOnEscape) {
    event.preventDefault()
    emit('close')
    return
  }
  if (event.key !== 'Tab') return

  const elements = focusables()
  if (!elements.length) {
    event.preventDefault()
    focusHeading()
    return
  }

  const active = document.activeElement
  const index = elements.indexOf(active)
  event.preventDefault()
  const nextIndex =
    index === -1
      ? event.shiftKey
        ? elements.length - 1
        : 0
      : (index + (event.shiftKey ? -1 : 1) + elements.length) % elements.length
  elements[nextIndex].focus()
}

const restoreFocus = () => {
  nextTick(() => {
    if (previousFocus && document.body.contains(previousFocus)) {
      previousFocus.focus({ preventScroll: true })
      return
    }
    document.querySelector('[data-announcement-header-bell]:not([disabled])')?.focus({
      preventScroll: true
    })
  })
}

onMounted(() => {
  previousFocus = document.activeElement
  document.body.classList.add('announcement-modal-open')
  window.addEventListener('keydown', onKeydown)
  nextTick(focusHeading)
})

watch(
  () => props.focusKey,
  () => nextTick(focusHeading)
)

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  document.body.classList.remove('announcement-modal-open')
})

// Wait for the inert wrapper to be removed before trying to focus the page again.
onBeforeUnmount(restoreFocus)
</script>

<style scoped>
.announcement-modal-layer {
  position: fixed;
  inset: 0;
  z-index: 10010;
  font-family: var(--font-theme);
}

.announcement-modal-backdrop {
  position: absolute;
  inset: 0;
  background: rgba(3, 4, 94, 0.64);
  -webkit-backdrop-filter: blur(3px);
  backdrop-filter: blur(3px);
}

.announcement-modal-position {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  padding: 24px 12px;
  box-sizing: border-box;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.announcement-modal-host {
  display: flex;
  justify-content: center;
  width: 100%;
  max-width: 100%;
  margin: auto 0;
}

@media (max-width: 600px) {
  .announcement-modal-position {
    padding:
      calc(12px + env(safe-area-inset-top))
      12px
      calc(12px + env(safe-area-inset-bottom));
  }
}
</style>
