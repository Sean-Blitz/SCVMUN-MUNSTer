<template>
  <div
    ref="rootEl"
    class="screensaver"
    role="dialog"
    aria-modal="true"
    aria-label="SCVMUN screensaver"
    tabindex="-1"
  >
    <StarfieldCanvas :scroll-driven="false" />

    <div class="screensaver-title">
      <h1 class="wordmark" aria-label="SCVMUN MUNSTer">
        <span aria-hidden="true">SCVMUN MUNSTer</span>
      </h1>
    </div>

    <div
      v-for="corner in corners"
      :key="corner.key"
      class="corner"
      :class="`corner--${corner.key}`"
      tabindex="0"
    >
      {{ corner.text }}
    </div>

    <button type="button" class="close" aria-label="Close screensaver" @click="screensaver.close()">
      <span class="close-label">Close<span class="close-extra"> screensaver</span></span>
      <span class="close-cue" aria-hidden="true"></span>
    </button>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import StarfieldCanvas from '@/components/StarfieldCanvas.vue'
import { SCREENSAVER_CORNER_TEXT } from '@/config/screensaver'
import { useScreensaverStore } from '@/stores/screensaver'

const screensaver = useScreensaverStore()
const rootEl = ref(null)

const corners = computed(() =>
  Object.entries(SCREENSAVER_CORNER_TEXT)
    .filter(([, text]) => typeof text === 'string' && text.trim())
    .map(([key, text]) => ({ key, text }))
)

const onKeydown = (event) => {
  if (event.key === 'Escape') screensaver.close()
}

let previousOverflow = ''

onMounted(() => {
  previousOverflow = document.body.style.overflow
  document.body.style.overflow = 'hidden'
  window.addEventListener('keydown', onKeydown)
  rootEl.value?.focus({ preventScroll: true })
})

onBeforeUnmount(() => {
  document.body.style.overflow = previousOverflow
  window.removeEventListener('keydown', onKeydown)
})
</script>

<style scoped>
.screensaver {
  position: fixed;
  inset: 0;
  z-index: 10000;
  overflow: hidden;
  background-color: #01020a;
  color: #f7efd8;
  font-family: var(--font-ui);
}

.screensaver:focus {
  outline: none;
}

.screensaver-title {
  position: absolute;
  inset: 0;
  z-index: 1;
  display: grid;
  place-items: center;
  padding: 0 24px;
  pointer-events: none;
}

.wordmark {
  margin: 0;
  display: inline-block;
  font-family: var(--font-display);
  font-size: clamp(2.05rem, 6.9vw, 4.9rem);
  font-weight: 400;
  line-height: 1.25;
  letter-spacing: 0.02em;
  text-align: center;
  white-space: nowrap;
  color: #f7efd8;
  text-shadow: 0 0 32px rgba(232, 198, 4, 0.18), 0 2px 28px rgba(1, 2, 10, 0.75);

  -webkit-mask-image: linear-gradient(
    90deg,
    #000 0%,
    #000 45%,
    transparent 55%,
    transparent 100%
  );
  mask-image: linear-gradient(
    90deg,
    #000 0%,
    #000 45%,
    transparent 55%,
    transparent 100%
  );
  -webkit-mask-size: 300% 100%;
  mask-size: 300% 100%;
  -webkit-mask-repeat: no-repeat;
  mask-repeat: no-repeat;
  -webkit-mask-position: 100% 0;
  mask-position: 100% 0;
  animation: wordmark-reveal 2.5s cubic-bezier(0.22, 0.61, 0.36, 1) 0.35s both;
}

@keyframes wordmark-reveal {
  from {
    -webkit-mask-position: 100% 0;
    mask-position: 100% 0;
  }
  to {
    -webkit-mask-position: 0% 0;
    mask-position: 0% 0;
  }
}

/* Four invisible hover targets. The glass card and white copy exist only while one is
   hovered or keyboard-focused; nothing about them sits on screen at rest. */
.corner {
  position: absolute;
  z-index: 2;
  box-sizing: border-box;
  max-width: min(260px, 24vw);
  padding: 14px 18px;
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.28);
  border-radius: 18px;
  color: #ffffff;
  font-family: var(--font-display);
  font-size: clamp(0.72rem, 0.9vw, 0.9rem);
  line-height: 1.5;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  white-space: pre-line;
  overflow-wrap: anywhere;
  cursor: default;
  outline: none;

  background:
    radial-gradient(
      120% 140% at 12% 0%,
      rgba(255, 255, 255, 0.36),
      rgba(255, 255, 255, 0.08) 42%,
      rgba(255, 255, 255, 0) 70%
    ),
    linear-gradient(
      135deg,
      rgba(255, 255, 255, 0.16),
      rgba(118, 156, 255, 0.08) 50%,
      rgba(255, 255, 255, 0.04)
    );
  background-color: rgba(5, 10, 35, 0.35);
  -webkit-backdrop-filter: blur(18px) saturate(160%);
  backdrop-filter: blur(18px) saturate(160%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.48),
    inset 0 -1px 0 rgba(255, 255, 255, 0.08),
    0 18px 45px rgba(0, 0, 0, 0.32);

  opacity: 0;
  transform: translate3d(0, 6px, 0) scale(0.97);
  transition:
    opacity 0.28s ease,
    transform 0.36s cubic-bezier(0.22, 0.8, 0.22, 1);
}

.corner::after {
  content: '';
  position: absolute;
  inset: -40%;
  background: linear-gradient(115deg, transparent 38%, rgba(255, 255, 255, 0.18) 50%, transparent 62%);
  transform: translateX(-70%) rotate(8deg);
  pointer-events: none;
  transition: transform 0.8s cubic-bezier(0.22, 0.8, 0.22, 1);
}

.corner:hover,
.corner:focus-visible {
  opacity: 1;
  transform: none;
}

.corner:hover::after,
.corner:focus-visible::after {
  transform: translateX(70%) rotate(8deg);
}

.corner--topLeft {
  top: 24px;
  left: 24px;
}

.corner--topRight {
  top: 24px;
  right: 24px;
  text-align: right;
}

.corner--bottomLeft {
  bottom: 24px;
  left: 24px;
}

.corner--bottomRight {
  right: 24px;
  bottom: 24px;
  text-align: right;
}

.close {
  position: absolute;
  bottom: 28px;
  left: 50%;
  z-index: 3;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 10px 16px;
  border: 0;
  border-radius: 14px;
  background: transparent;
  color: rgba(247, 239, 216, 0.68);
  font-family: var(--font-display);
  font-size: 0.82rem;
  line-height: 1;
  letter-spacing: 0.26em;
  text-indent: 0.26em;
  text-transform: uppercase;
  white-space: nowrap;
  cursor: pointer;
  transform: translateX(-50%);
  transition: color 0.2s ease;
}

.close:hover {
  color: #f7efd8;
}

.close:focus-visible {
  outline: 2px solid rgba(232, 198, 4, 0.8);
  outline-offset: 8px;
}

.close-cue {
  width: 12px;
  height: 12px;
  border-right: 1.5px solid currentColor;
  border-bottom: 1.5px solid currentColor;
  animation: close-cue-bob 1.9s ease-in-out infinite;
}

@keyframes close-cue-bob {
  0%, 100% { transform: rotate(225deg) translate(0, 0); }
  50% { transform: rotate(225deg) translate(4px, 4px); }
}

@media (max-width: 640px) {
  .wordmark {
    font-size: clamp(1.7rem, 9.2vw, 2.7rem);
  }

  .corner {
    max-width: 24vw;
    padding: 10px 12px;
    border-radius: 14px;
    font-size: 0.68rem;
    letter-spacing: 0.06em;
  }

  .corner--topLeft,
  .corner--topRight {
    top: 16px;
  }

  .corner--topLeft,
  .corner--bottomLeft {
    left: 16px;
  }

  .corner--topRight,
  .corner--bottomRight {
    right: 16px;
  }

  .corner--bottomLeft,
  .corner--bottomRight {
    bottom: 16px;
  }

  .close {
    bottom: 18px;
    font-size: 0.72rem;
  }

  .close-extra {
    display: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .wordmark {
    animation: none;
    -webkit-mask: none;
    mask: none;
  }

  .corner,
  .corner::after,
  .close-cue {
    transition: none;
    animation: none;
  }
}
</style>
