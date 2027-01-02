<template>
  <div class="page-container" :class="{ 'is-status': isStatus }">
    <!-- Conference links live in the blue strip, above the cream panel. Event Program is
         built into the frontend and always leads; admin-managed buttons follow it. -->
    <button
      type="button"
      class="login-menu-toggle"
      aria-label="Conference links"
      aria-controls="login-links"
      :aria-expanded="menuOpen"
      @click="menuOpen = !menuOpen"
    >
      <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor"
           stroke-width="1.8" stroke-linecap="round" aria-hidden="true">
        <path v-if="!menuOpen" d="M4 7h16M4 12h16M4 17h16" />
        <path v-else d="m6 6 12 12M18 6 6 18" />
      </svg>
    </button>

    <nav
      id="login-links"
      class="login-links"
      :class="{
        'is-revealed': linksRevealed,
        'is-open': menuOpen,
        'is-crowded': visibleLoginLinks.length >= 4
      }"
      :inert="!revealed"
      :aria-hidden="!revealed"
      aria-label="Conference links"
    >
      <div class="login-links-inner" @click="menuOpen = false">
        <RouterLink :to="{ name: 'event-program' }" class="login-link">
          <span>Event Program</span>
        </RouterLink>
        <component
          :is="isExternalLink(link.url) ? 'a' : RouterLink"
          v-for="link in visibleLoginLinks"
          :key="link.id"
          class="login-link"
          v-bind="linkAttrs(link)"
        >
          <span>{{ link.label }}</span>
          <svg
            v-if="isExternalLink(link.url)"
            class="login-link-icon"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <path d="M14 4h6v6" />
            <path d="M20 4 10.5 13.5" />
            <path d="M18 13v5a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h5" />
          </svg>
        </component>
      </div>
    </nav>

    <main class="panel" :class="{ 'is-revealed': revealed }">
      <!-- Decorative wireframe globe behind the content. It lives inside the cream panel so
           it never reaches the blue strip, and is clipped at the panel's top edge.
           Purely ornamental: hidden from assistive tech and never captures pointer events. -->
      <div class="globe-backdrop" aria-hidden="true">
        <div class="globe-tilt">
          <div class="globe-spin">
            <span
              v-for="i in 12"
              :key="`meridian-${i}`"
              class="globe-ring globe-meridian"
              :style="{ transform: `rotateY(${i * 15}deg)` }"
            ></span>
            <span
              v-for="lat in [-75, -60, -45, -30, -15, 0, 15, 30, 45, 60, 75]"
              :key="`lat-${lat}`"
              class="globe-ring globe-latitude"
              :style="{ '--lat': `${lat}deg` }"
            ></span>
          </div>
        </div>
      </div>

      <RouterView v-slot="{ Component }">
        <component :is="Component" :revealed="revealed" />
      </RouterView>
    </main>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import apiClient from '@/api/client'

const route = useRoute()
const isStatus = computed(() => route.name === 'site-status')

// ---------- Top-of-screen conference links ----------
// The Event Program button is always rendered; the others are admin-managed via Displays.
// Absolute http(s) addresses open in a new tab (hence the exit icon); a same-site path such
// as "/program" uses the router. The button group is shared by sign-in and Site Status.
const loginLinks = ref([])
const menuOpen = ref(false)
const linksLoaded = ref(false)
let linksFallbackTimer = null

const resolveLink = (value) => {
  if (typeof value !== 'string') return null
  const url = value.trim()
  if (!url || url.includes('\\')) return null
  if (url.startsWith('/') && !url.startsWith('//')) return url
  try {
    const parsed = new URL(url)
    return parsed.protocol === 'http:' || parsed.protocol === 'https:' ? parsed.href : null
  } catch {
    return null
  }
}

const visibleLoginLinks = computed(() =>
  loginLinks.value.filter((link) => resolveLink(link.url))
)
const isExternalLink = (url) => /^https?:\/\//i.test(String(url || '').trim())
const linkAttrs = (link) =>
  isExternalLink(link.url)
    ? { href: resolveLink(link.url), target: '_blank', rel: 'noopener noreferrer' }
    : { to: resolveLink(link.url) }

const loadLoginLinks = async () => {
  // A slow or hanging request must not keep the built-in Event Program button hidden.
  linksFallbackTimer = setTimeout(() => {
    linksLoaded.value = true
  }, 1000)
  try {
    const response = await apiClient.get('/conference/links')
    loginLinks.value = Array.isArray(response.data?.links) ? response.data.links : []
  } catch {
    // The global interceptor reports the failure; the Event Program button still appears.
    loginLinks.value = []
  } finally {
    clearTimeout(linksFallbackTimer)
    linksFallbackTimer = null
    linksLoaded.value = true
  }
}

// ---------- Load-in sequence (presentation only) ----------
// The page opens on the logo alone. A short beat later the sign-in stage parts into its
// halves and the footer note wipes in. Anyone who has asked for less motion gets the finished
// arrangement immediately. Site Status uses the same reveal so the shell never jumps.
const REVEAL_DELAY_MS = 300
const prefersReducedMotion = () =>
  typeof window !== 'undefined' &&
  !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
const revealed = ref(prefersReducedMotion())
let revealTimer = null

const linksRevealed = computed(() => revealed.value && linksLoaded.value)

onMounted(loadLoginLinks)
onBeforeUnmount(() => {
  clearTimeout(linksFallbackTimer)
})

onMounted(() => {
  if (revealed.value) return
  revealTimer = setTimeout(() => {
    revealed.value = true
  }, REVEAL_DELAY_MS)
})

onBeforeUnmount(() => {
  clearTimeout(revealTimer)
})
</script>

<style scoped>
/* GENERAL LAYOUT */
.page-container {
  /* SCVMUN palette: the sign-in sheet is navy ink on warm paper, ruled in gold. */
  --surface-raised: #fbf7ea;
  --ink: #03045e;
  --ink-soft: rgba(3, 4, 94, 0.72);
  --ink-faint: rgba(3, 4, 94, 0.5);
  --deep-blue: #03045e;
  --rule: rgba(3, 4, 94, 0.12);
  --rule-faint: rgba(3, 4, 94, 0.12);
  --gold: #e8c604;
  min-height: 100vh;
  position: relative;
  display: flex;
  flex-direction: column;
  background-color: var(--deep-blue);
  color: var(--ink);
  font-family: var(--font-ui);
}

/* ---------- BACKGROUND GLOBE: a faint rotating wireframe behind everything ---------- */
.globe-backdrop {
  position: absolute;
  inset: 0;
  z-index: 0;
  overflow: hidden;
  pointer-events: none;
  perspective: 1400px;
  color: var(--gold);
  opacity: 0.26;
}

/* Site Status is denser than the sign-in stage; keep the globe as a water-mark rather than
   letting its rings compete with the day blocks and the notice. */
.page-container.is-status .globe-backdrop {
  opacity: 0.12;
}

.globe-tilt {
  /* A large globe that bleeds off narrow windows instead of shrinking to nothing. Its
     lower half is allowed to run past the bottom of the panel/screen. */
  --g: min(135vmin, 1100px);
  position: absolute;
  top: 44%;
  left: 50%;
  width: var(--g);
  height: var(--g);
  transform-style: preserve-3d;
  transform: translate(-50%, -50%) rotateZ(-23deg) rotateY(16deg) rotateX(-25deg);
}

.globe-spin {
  position: absolute;
  inset: 0;
  transform-style: preserve-3d;
  animation: globe-spin 100s linear infinite;
}

.globe-ring {
  position: absolute;
  display: block;
  border: 1.9px solid currentColor;
  border-radius: 50%;
  box-sizing: border-box;
}

.globe-meridian {
  inset: 0;
}

.globe-latitude {
  top: 50%;
  left: 50%;
  width: calc(var(--g) * cos(var(--lat)));
  height: calc(var(--g) * cos(var(--lat)));
  transform: translate(-50%, -50%) translateY(calc(var(--g) * sin(var(--lat)) * -0.5))
    rotateX(90deg);
}

@keyframes globe-spin {
  to {
    transform: rotateY(360deg);
  }
}

/* ---------- LOGIN-SCREEN LINKS: the buttons in the blue strip ---------- */
.login-links {
  position: absolute;
  top: 24px;
  left: 0;
  right: 0;
  z-index: 2;
  display: flex;
  justify-content: center;
  /* Keep clear of the floating screensaver button in the top-right corner. */
  padding: 0 72px;
}

.login-links-inner {
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: 12px;
  max-width: 100%;

  /* Reverse fade, left to right: the same mask as the note at the foot of the panel. The
     mask is three times the row's width and starts parked on its transparent third. */
  -webkit-mask-image: linear-gradient(
    90deg,
    #000 0%,
    #000 33.333%,
    transparent 66.667%,
    transparent 100%
  );
  mask-image: linear-gradient(
    90deg,
    #000 0%,
    #000 33.333%,
    transparent 66.667%,
    transparent 100%
  );
  -webkit-mask-repeat: no-repeat;
  mask-repeat: no-repeat;
  -webkit-mask-size: 300% 100%;
  mask-size: 300% 100%;
  -webkit-mask-position: 100% 0;
  mask-position: 100% 0;
}

.login-links.is-revealed .login-links-inner {
  animation: login-links-wipe 1.2s cubic-bezier(0.22, 0.61, 0.36, 1) 0.15s both;
}

@keyframes login-links-wipe {
  from {
    -webkit-mask-position: 100% 0;
    mask-position: 100% 0;
  }
  to {
    -webkit-mask-position: 0 0;
    mask-position: 0 0;
  }
}

.login-link {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 4px 6px;
  border: none;
  background: none;
  color: var(--gold);
  font-size: 1.08rem;
  font-weight: 450;
  letter-spacing: 0.03em;
  text-decoration: none;
  transition: color 0.2s ease;
}

.login-link:hover {
  color: #fff3a6;
  text-decoration: underline;
  text-underline-offset: 4px;
}

.login-link:focus-visible {
  outline: 2px solid var(--gold);
  outline-offset: 4px;
  border-radius: 4px;
}

.login-link-icon {
  flex: none;
  width: 14px;
  height: 14px;
}

/* Many destinations: tighten the row so buttons still fit on one line on desktop. */
.login-links.is-crowded .login-links-inner {
  gap: 8px;
}

.login-links.is-crowded .login-link {
  padding: 4px 4px;
  font-size: 0.98rem;
}

/* ---------- PANEL: the paper sheet that holds sign-in or Site Status ---------- */
.panel {
  position: relative;
  z-index: 1;
  flex: 1;
  /* A single slim hint of the old night sky above the gold rule. */
  margin-top: clamp(90px, 2vh, 100px);
  padding: 80px 24px 56px;
  background-color: var(--surface-raised);
  color: var(--ink);
  border-top: 2px solid var(--gold);
  border-radius: 32px 32px 0 0;
  box-shadow: 0 -18px 55px rgba(3, 4, 94, 0.08);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  align-items: center;
  /* The cream panel is the screen: its content sits vertically centred, not up top. */
  justify-content: center;
}

/* Responsive adjustment for small screens */
@media (max-width: 640px) {
  .panel {
    padding: 48px 20px 44px;
    border-radius: 24px 24px 0 0;
  }
}

/* The hamburger is the only link control on phones; it stays hidden on wider screens. */
.login-menu-toggle {
  display: none;
}

/* ---------- MOBILE: hamburger links, no globe ---------- */
@media (max-width: 768px) {
  .globe-backdrop {
    display: none;
  }

  .login-menu-toggle {
    display: inline-grid;
    place-items: center;
    position: absolute;
    top: 16px;
    left: 16px;
    z-index: 4;
    width: 42px;
    height: 42px;
    padding: 0;
    border: 1px solid rgba(232, 198, 4, 0.45);
    border-radius: 12px;
    background-color: transparent;
    color: var(--gold);
    cursor: pointer;
  }

  .login-menu-toggle:focus-visible {
    outline: 2px solid var(--gold);
    outline-offset: 2px;
  }

  .login-links {
    top: 66px;
    left: 12px;
    right: 12px;
    display: none;
    justify-content: stretch;
    padding: 0;
  }

  .login-links.is-open {
    display: flex;
  }

  .login-links-inner {
    flex-direction: column;
    align-items: stretch;
    flex-wrap: nowrap;
    gap: 0;
    width: 100%;
    padding: 6px;
    border: 1px solid rgba(232, 198, 4, 0.35);
    max-height: calc(100svh - 84px);
    overflow-y: auto;
    border-radius: 14px;
    background-color: var(--deep-blue);
    box-shadow: 0 18px 40px -18px rgba(0, 0, 0, 0.55);
    -webkit-mask-image: none;
    mask-image: none;
  }

  .login-links.is-revealed .login-links-inner {
    animation: none;
  }

  .login-link {
    justify-content: space-between;
    padding: 12px 10px;
    border-bottom: 1px solid rgba(232, 198, 4, 0.16);
    font-size: 1.02rem;
  }

  .login-link:last-child {
    border-bottom: none;
  }
}

/* Reduced motion: no pause, no travel, no wipe - just the finished screen. */
@media (prefers-reduced-motion: reduce) {
  .login-links-inner {
    -webkit-mask-image: none;
    mask-image: none;
  }

  .login-links.is-revealed .login-links-inner {
    animation: none;
  }

  .globe-spin {
    animation: none;
  }
}
</style>
