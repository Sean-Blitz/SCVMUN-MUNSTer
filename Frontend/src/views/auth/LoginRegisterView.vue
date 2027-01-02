<template>
  <div class="page-container">
    <!-- Conference buttons live in the blue strip, above the cream panel. The Event
         Program is built into the frontend and always leads the group; the admin-managed
         buttons follow it, so both are centred together as one row. -->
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
      <!-- Decorative wireframe globe behind the sign-in content. It lives inside the cream
           panel so it never reaches the blue strip, and is clipped at the panel's top edge.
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

      <!-- The logo arrives alone in the middle, then the stage parts: logo to the left,
           sign-in group to the right, each the same distance from the centre. -->
      <div class="auth-stage">
        <div class="logo-col">
          <img
            src="@/assets/logo-mark.png"
            alt="SCVMUN Logo"
            class="panel-logo"
          />
        </div>

        <div class="auth-col" :inert="!revealed">
          <div class="auth-card">
            <h2>Sign in / register</h2>

            <form @submit.prevent class="auth-form">
              <div class="input-group">
                <span class="icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor"
                       stroke-width="1.6" stroke-linecap="round">
                    <path d="M9.2 4.6 7.7 19.4" />
                    <path d="M16.3 4.6 14.8 19.4" />
                    <path d="M4.7 9.2h14.6" />
                    <path d="M4.4 14.8h14.6" />
                  </svg>
                </span>
                <input 
                  type="text" 
                  v-model="userHash" 
                  placeholder="Access code"
                  required
                />
              </div>

              <div class="input-group">
                <span class="icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor"
                       stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
                    <rect x="5" y="10.6" width="14" height="9.4" rx="2.6" />
                    <path d="M8.6 10.6V8.2a3.4 3.4 0 0 1 6.8 0v2.4" />
                    <path d="M12 14.2 13.3 15.8 12 17.4 10.7 15.8Z" fill="currentColor" stroke="none" />
                  </svg>
                </span>
                <input 
                  type="password" 
                  v-model="userPassword" 
                  placeholder="Password" 
                  required
                />
              </div>

              <div v-if="captchaEnabled" class="captcha-group">
                <div ref="captchaContainer" class="captcha-widget"></div>
                <p v-if="captchaError" class="captcha-error">{{ captchaError }}</p>
              </div>

              <div class="button-group">
                <button
                  type="button"
                  class="placard-btn placard-btn-primary"
                  :disabled="isLoading || captchaPending"
                  @click="handleLogin"
                >
                  <span class="placard-flag" :class="{ 'is-empty': !loginFlag }" aria-hidden="true">
                    <Transition name="placard-flag">
                      <img
                        v-if="loginFlag"
                        :key="loginFlag"
                        :src="loginFlag"
                        alt=""
                        class="placard-flag-img"
                      />
                    </Transition>
                  </span>
                  <span class="placard-label">Log In</span>
                </button>

                <button
                  type="button"
                  class="placard-btn"
                  :disabled="isLoading || captchaPending"
                  @click="handleRegister"
                >
                  <span class="placard-flag" :class="{ 'is-empty': !registerFlag }" aria-hidden="true">
                    <Transition name="placard-flag">
                      <img
                        v-if="registerFlag"
                        :key="registerFlag"
                        :src="registerFlag"
                        alt=""
                        class="placard-flag-img"
                      />
                    </Transition>
                  </span>
                  <span class="placard-label">Register</span>
                </button>
              </div>
            </form>

            <p class="registration-note">
              If this is your first time, enter your access code and choose a password, then press
              <strong>Register</strong>. Use the same code and password to log in from
              then on.
            </p>

            <p class="forgot-password">
              Forgot your password? Email sg@scvmun.com and we will reissue your access code so
              you can choose a new one.
            </p>
          </div>
        </div>
      </div>

      <p class="page-note" :inert="!revealed" :aria-hidden="!revealed">
        Your access code is personal, so please do not share it with other delegates. If you do
        not have one yet, ask your advisor.
      </p>
    </main>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { getHomeRouteForRole } from '@/router'
import apiClient from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'

const router = useRouter()
const authStore = useAuthStore()
const toastStore = useToastStore()

// Unified reactive state for both actions
const userHash = ref('')
const userPassword = ref('')
const isLoading = ref(false)

// ---------- Placard flags ----------
// Drop flag SVGs (or PNG/WebP/JPG) into src/assets/flags and they cycle slowly, in
// filename order. Use a numeric prefix when a specific order matters. The flag box is
// reserved even while the folder is empty, so the labels already sit to its right.
// Log In walks the list forwards; Register starts at the other end and walks it back, so
// the two placards show different flags rather than mirroring each other.
const FLAG_INTERVAL_MS = 5000
const flagFiles = import.meta.glob('../../assets/flags/*.{svg,png,jpg,jpeg,webp}', {
  eager: true,
  query: '?url',
  import: 'default'
})
const flagUrls = Object.entries(flagFiles)
  .sort(([a], [b]) => a.localeCompare(b, undefined, { numeric: true }))
  .map(([, url]) => url)
const flagIndex = ref(0)
const loginFlag = computed(() => flagUrls[flagIndex.value] ?? null)
const registerFlag = computed(
  () => flagUrls[flagUrls.length - 1 - flagIndex.value] ?? null
)
let flagTimer = null

const preloadFlag = (url) => {
  if (!url) return
  const image = new Image()
  image.src = url
}

const preloadNextFlags = (index) => {
  if (!flagUrls.length) return
  const next = index % flagUrls.length
  preloadFlag(flagUrls[next])
  preloadFlag(flagUrls[flagUrls.length - 1 - next])
}

// ---------- Top-of-screen conference links ----------
// The Event Program is built into the frontend; the other buttons are admin-managed via
// Displays. Absolute http(s) addresses open in a new tab (hence the exit icon); a same-site
// path like "/program" uses the router.
const loginLinks = ref([])
// Phones show one hamburger button instead of the full row; this is its open state.
const menuOpen = ref(false)
// The Event Program button is always rendered, so `linksLoaded` lets the reverse fade wait
// for the admin-managed buttons too; the group arrives together instead of some buttons
// popping in after the wipe has finished.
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
    // The global interceptor has already reported the failure; the Event Program button
    // still appears, with no admin-managed buttons beside it.
    loginLinks.value = []
  } finally {
    clearTimeout(linksFallbackTimer)
    linksFallbackTimer = null
    linksLoaded.value = true
  }
}

onMounted(loadLoginLinks)
onBeforeUnmount(() => {
  clearTimeout(linksFallbackTimer)
})

// ---------- Human check (Cloudflare Turnstile) ----------
// The site key is public and baked in at build time, so leaving it unset disables the
// widget completely - which is how development runs, matching the backend's behaviour
// when TURNSTILE_SECRET_KEY is absent.
const turnstileSiteKey = import.meta.env.VITE_TURNSTILE_SITE_KEY || ''
const captchaEnabled = Boolean(turnstileSiteKey)
const TURNSTILE_SCRIPT = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit'

const captchaContainer = ref(null)
const captchaToken = ref('')
const captchaWidgetId = ref(null)
const captchaError = ref('')

// Turnstile tokens are single-use and expire after 5 minutes, so a submission needs one
// that this page has just obtained: until the callback fires there is nothing to send.
const captchaPending = computed(() => captchaEnabled && !captchaToken.value)

let scriptPromise = null

const loadTurnstile = () => {
  if (window.turnstile) return Promise.resolve()
  if (scriptPromise) return scriptPromise

  scriptPromise = new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = TURNSTILE_SCRIPT
    script.async = true
    script.defer = true
    script.onload = () => resolve()
    script.onerror = () => reject(new Error('Turnstile failed to load'))
    document.head.appendChild(script)
  })

  return scriptPromise
}

const renderCaptcha = () => {
  if (!captchaEnabled || !window.turnstile || !captchaContainer.value) return

  captchaWidgetId.value = window.turnstile.render(captchaContainer.value, {
    sitekey: turnstileSiteKey,
    theme: 'light',
    // Must match captcha.ACTION in the backend: Siteverify echoes this back and the server
    // rejects a token minted for any other action.
    action: 'auth',
    // Stays out of the way unless Cloudflare decides an interactive challenge is needed.
    appearance: 'interaction-only',
    // Fetch a fresh token when the old one expires behind the five-minute limit.
    'refresh-expired': 'auto',
    callback: (token) => {
      captchaToken.value = token
      captchaError.value = ''
    },
    'expired-callback': () => { captchaToken.value = '' },
    'timeout-callback': () => { captchaToken.value = '' },
    'error-callback': () => {
      captchaToken.value = ''
      captchaError.value = 'The human check failed to run. Please refresh the page.'
    }
  })
}

// A failed submit has consumed the token (they are single-use), so the next attempt needs
// a fresh one. Safe to call on any error, including a network failure.
const resetCaptcha = () => {
  captchaToken.value = ''
  if (captchaWidgetId.value !== null && window.turnstile) {
    window.turnstile.reset(captchaWidgetId.value)
  }
}

const captchaHeaders = () =>
  captchaEnabled && captchaToken.value ? { 'X-Turnstile-Token': captchaToken.value } : {}

onMounted(async () => {
  if (!captchaEnabled) return
  try {
    await loadTurnstile()
    renderCaptcha()
  } catch (error) {
    captchaError.value = 'The human check could not load. Please refresh the page.'
  }
})

onBeforeUnmount(() => {
  if (captchaWidgetId.value !== null && window.turnstile) {
    window.turnstile.remove(captchaWidgetId.value)
  }
})

// ---------- Load-in sequence (presentation only) ----------
// The page opens on the logo alone. A short beat later the stage parts into its two
// halves; the bottom note wipes in from the left once that motion is under way. Anyone
// who has asked for less motion gets the finished arrangement immediately.
const REVEAL_DELAY_MS = 300
const prefersReducedMotion = () =>
  typeof window !== 'undefined' &&
  !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
const revealed = ref(prefersReducedMotion())
let revealTimer = null

const linksRevealed = computed(() => revealed.value && linksLoaded.value)

// Flags advance slowly, and only while the tab is on screen. A single flag (or reduced
// motion) simply holds still; the first flag shows immediately either way.
onMounted(() => {
  if (flagUrls.length < 2 || prefersReducedMotion()) return
  preloadNextFlags(1)
  flagTimer = window.setInterval(() => {
    if (document.visibilityState !== 'visible') return
    flagIndex.value = (flagIndex.value + 1) % flagUrls.length
    preloadNextFlags(flagIndex.value + 1)
  }, FLAG_INTERVAL_MS)
})

onBeforeUnmount(() => {
  if (flagTimer) window.clearInterval(flagTimer)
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

const handleLogin = async () => {
  if (!userHash.value || !userPassword.value) {
    toastStore.showToast('Enter your access code and password.', 'error')
    return
  }
  if (captchaPending.value) {
    toastStore.showToast('Complete the human check first.', 'error')
    return
  }

  isLoading.value = true
  try {
    // 1. Send credentials to backend login endpoint
    const response = await apiClient.post(
      '/auth/login',
      { hash: userHash.value, password: userPassword.value },
      { headers: captchaHeaders() }
    )

    // 2. Extract returned user and token
    const { user, token } = response.data

    // 3. Save session into Pinia Auth Store
    authStore.setAuth(user, token)

    toastStore.showToast(`Signed in as ${user.name || 'your account'}.`, 'success')

    // 4. Redirect based on their role
    router.push(getHomeRouteForRole(user.role))
  } catch (error) {
    // Backend error message will automatically trigger via the global Toast Interceptor
    resetCaptcha()
  } finally {
    isLoading.value = false
  }
}

const handleRegister = async () => {
  if (!userHash.value || !userPassword.value) {
    toastStore.showToast('Enter your access code and password.', 'error')
    return
  }
  if (captchaPending.value) {
    toastStore.showToast('Complete the human check first.', 'error')
    return
  }

  isLoading.value = true
  try {
    // 1. Send registration payload to backend
    const response = await apiClient.post(
      '/auth/register',
      { hash: userHash.value, password: userPassword.value },
      { headers: captchaHeaders() }
    )

    const { user, token } = response.data

    // 2. Save session into Pinia Auth Store
    authStore.setAuth(user, token)

    toastStore.showToast('Your account has been created and you are signed in.', 'success')

    // 3. Redirect to role portal
    router.push(getHomeRouteForRole(user.role))
  } catch (error) {
    // Backend error message handles popup automatically
    resetCaptcha()
  } finally {
    isLoading.value = false
  }
}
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
  /* Tilted on its axis (z) and pitched so the northern hemisphere faces the viewer (x),
     with a slight turn on y for a three-quarter, seen-from-space feel. */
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

/* The links are grouped in their own row so the reverse fade sweeps the buttons
   themselves rather than the whole width of the strip. */
.login-links-inner {
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: 12px;
  max-width: 100%;

  /* Reverse fade, left to right: the same mask as the note at the foot of the panel. It is
     three times the row's width and parked on its transparent third, hiding the buttons
     completely. The reveal slides the mask left, so the opaque edge uncovers the buttons
     from the left and the soft ramp between the two sections gives the wipe its fade. */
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
  /* A beat behind the columns so the eye reads the split first. */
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

/* ---------- PANEL: the account access card, anchored at the foot of the page ---------- */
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

/* ---------- TWO-COLUMN STAGE ----------
   The columns are equal halves with no gap: the logo sits alone in the centre first, then
   each half slides to its own side. Because the halves are the same width, the finished
   logo and sign-in group sit exactly as far from the centre as each other. */
.auth-stage {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: 1fr 1fr;
  align-items: center;
  width: 100%;
  max-width: 1180px;
}

.logo-col,
.auth-col {
  display: flex;
  align-items: center;
  justify-content: center;
  min-width: 0;
}

.logo-col {
  /* Pulled half a column to the right: its centre lands on the stage's centre. */
  transform: translateX(50%);
  transition: transform 0.85s cubic-bezier(0.22, 0.61, 0.36, 1);
}

.auth-col {
  /* Mirrored, awaiting the reveal on the opposite side. */
  transform: translateX(-50%);
  opacity: 0;
  transition:
    transform 0.85s cubic-bezier(0.22, 0.61, 0.36, 1),
    opacity 0.65s ease;
}

.panel.is-revealed .logo-col {
  transform: translateX(0);
}

.panel.is-revealed .auth-col {
  transform: translateX(0);
  opacity: 1;
}

.panel-logo {
  position: relative;
  z-index: 1;
  display: block;
  /* The mark carries the left half on its own, so it is roughly three times its old size. */
  width: clamp(180px, 22vw, 300px);
  height: auto;
  filter: drop-shadow(0 12px 28px rgba(3, 4, 94, 0.18));
}

/* FORM COLUMN - borderless, so it floats on the panel */
.auth-card {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 520px;
  margin-bottom: 0;
  background-color: transparent;
  padding: 0;
  border: none;
  border-radius: 0;
  box-shadow: none;
}

.auth-card h2 {
  /* Centred uppercase with tracking: letter-spacing also adds a gap AFTER the final glyph,
     and the browser counts that gap when it centres the line, so the word sits half a step
     to the left of the logo above it. Indenting the content box by one full step moves it
     back by exactly half - measured at 1.25px before and 0.25px after. */
  --tracking: 0.2em;
  font-family: var(--font-serif);
  font-size: 1.1rem;
  font-weight: 700;
  text-transform: uppercase;
  text-align: center;
  letter-spacing: var(--tracking);
  /* The same trailing-tracking correction. */
  text-indent: var(--tracking);
  margin: 0 0 38px;
  color: var(--ink-faint);
}

/* FORMS & INPUTS */
.auth-form {
  display: flex;
  flex-direction: column;
  gap: 30px;
}

/* Underline fields: no fill, no outline box, blue accent on focus. */
.input-group {
  display: flex;
  align-items: center;
  gap: 12px;
  background-color: transparent;
  border: none;
  border-bottom: 1px solid var(--rule);
  border-radius: 0;
  padding: 13px 2px;
  transition: border-color 0.2s ease;
}

.input-group:focus-within {
  border-bottom-color: #8a6d00;
}

.input-group input {
  flex: 1;
  background: transparent;
  border: none;
  color: var(--ink);
  padding-left: 0;
  font-size: 1.12rem;
  letter-spacing: 0.005em;
}

.input-group input:focus {
  outline: none;
}

.input-group input::placeholder {
  color: var(--ink-faint);
}

/* Field marks are drawn, not typed: one line-icon family, currentColor. */
.icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 19px;
  height: 19px;
  color: var(--ink-faint);
  transition: color 0.2s ease;
}

.icon svg {
  display: block;
  width: 100%;
  height: 100%;
}

.input-group:focus-within .icon {
  color: #8a6d00;
}

/* BUTTON GROUP (SIDE-BY-SIDE) */
.button-group {
  display: flex;
  gap: 14px;
  margin-top: 12px;
}

/* Placard buttons: a delegate nameplate resting on the paper sheet. The warm,
   slightly transparent fill lets the print and globe lines show through, and the
   hairline navy edge keeps the card part of the page instead of floating on it.
   The label sits at the card's centre while the flag rides at the left edge. */
.placard-btn {
  --placard-flag-width: 36px;
  --placard-flag-height: 27px;
  position: relative;
  flex: 1;
  min-height: 58px;
  padding: 10px 18px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid rgba(3, 4, 94, 0.26);
  border-radius: 3px;
  background: linear-gradient(
    180deg,
    rgba(255, 253, 246, 0.86) 0%,
    rgba(247, 241, 226, 0.86) 100%
  );
  color: var(--ink-soft);
  font-family: var(--font-ui);
  font-size: 0.84rem;
  font-weight: 700;
  line-height: 1.3;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  text-align: center;
  cursor: pointer;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.65),
    0 1px 1px rgba(3, 4, 94, 0.08),
    0 8px 16px -12px rgba(3, 4, 94, 0.45);
  transition:
    background-color 0.18s ease,
    border-color 0.18s ease,
    color 0.18s ease,
    box-shadow 0.18s ease,
    transform 0.12s ease;
}

/* Fixed 4:3 flag box: the exact size comes from the two custom properties above. */
.placard-flag {
  position: absolute;
  top: 50%;
  left: 28px;
  transform: translateY(-50%);
  flex: none;
  width: var(--placard-flag-width);
  height: var(--placard-flag-height);
  overflow: hidden;
  border-radius: 2px;
  background: #fffdf6;
  box-shadow:
    0 0 0 1px rgba(3, 4, 94, 0.18),
    0 1px 1px rgba(3, 4, 94, 0.08);
}

/* The side-by-side buttons near the narrow end of the two-column stage cannot
   afford the full flag inset without crowding "Register"; ease it left there. */
@media (min-width: 901px) and (max-width: 980px) {
  .placard-flag {
    left: 14px;
  }
}

.placard-flag.is-empty {
  background: rgba(3, 4, 94, 0.04);
  box-shadow: 0 0 0 1px rgba(3, 4, 94, 0.16);
}

.placard-flag-img {
  position: absolute;
  inset: 0;
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.placard-flag-enter-active,
.placard-flag-leave-active {
  transition: opacity 0.5s ease;
}

.placard-flag-enter-from,
.placard-flag-leave-to {
  opacity: 0;
}

.placard-label {
  flex: 1;
  min-width: 0;
  text-align: center;
}

/* Two hairline rules run in from the left and right edges and stop just short of
   the middle, so they never meet at the centre. Gold marks the primary action,
   blue the registration. */
.placard-btn::before,
.placard-btn::after {
  content: '';
  position: absolute;
  top: 7px;
  width: calc(50% - 8px);
  height: 2px;
  background: var(--ink);
  transition: background-color 0.18s ease;
}

.placard-btn::before {
  left: 0;
  border-radius: 0 2px 2px 0;
}

.placard-btn::after {
  right: 0;
  border-radius: 2px 0 0 2px;
}

.placard-btn-primary {
  border-color: rgba(3, 4, 94, 0.55);
  color: var(--ink);
}

.placard-btn-primary::before,
.placard-btn-primary::after {
  background: var(--gold);
}

.placard-btn:hover:not(:disabled) {
  border-color: rgba(3, 4, 94, 0.48);
  background: linear-gradient(
    180deg,
    rgba(255, 253, 246, 0.97) 0%,
    rgba(243, 236, 216, 0.97) 100%
  );
  color: var(--ink);
}

.placard-btn-primary:hover:not(:disabled) {
  border-color: var(--ink);
  background: linear-gradient(180deg, #0a1170 0%, #03045e 100%);
  color: #fff9e6;
}

.placard-btn:active:not(:disabled) {
  transform: translateY(1px);
  box-shadow:
    inset 0 1px 2px rgba(3, 4, 94, 0.2),
    0 1px 1px rgba(3, 4, 94, 0.08);
}

.placard-btn:focus-visible {
  outline: 2px solid #009ddb;
  outline-offset: 3px;
}

.placard-btn:disabled {
  cursor: wait;
  opacity: 0.55;
  transform: none;
}

.captcha-group {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}

.captcha-error {
  margin: 0;
  color: #b42318;
  font-size: 0.85rem;
  text-align: center;
}

/* CONTEXT TEXT */
.registration-note {
  margin-top: 34px;
  font-size: 0.95rem;
  color: var(--ink-soft);
  text-align: center;
  line-height: 1.6;
}

.registration-note strong {
  color: var(--ink);
}

.forgot-password {
  margin-top: 14px;
  text-align: center;
  font-size: 0.95rem;
  color: var(--ink-faint);
}

/* NOTE AT THE FOOT OF THE PANEL */
.page-note {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 640px;
  /* A fixed gap instead of `auto auto 0`: the note reads as the end of the form
     rather than sitting a screen away from it. */
  margin: 36px auto 0;
  padding-top: 30px;
  border-top: 1px solid var(--rule-faint);
  font-size: 0.94rem;
  line-height: 1.75;
  text-align: center;
  color: var(--ink-soft);

  /* Reverse fade, left to right. The mask is three times the note's width and starts
     parked on its transparent third, hiding the copy completely. In the reveal the mask
     travels left, so the opaque edge uncovers the text a little at a time from the left
     and the soft ramp between the two gives the wipe its fade. */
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

.panel.is-revealed .page-note {
  /* A beat behind the columns so the eye reads the split first. */
  animation: page-note-wipe 1.2s cubic-bezier(0.22, 0.61, 0.36, 1) 0.15s both;
}

@keyframes page-note-wipe {
  from {
    -webkit-mask-position: 100% 0;
    mask-position: 100% 0;
  }
  to {
    -webkit-mask-position: 0 0;
    mask-position: 0 0;
  }
}

/* Below two comfortable columns the stage stacks. The logo can no longer move left, so
   it stays put and the sign-in group rises into place instead. */
@media (max-width: 900px) {
  .auth-stage {
    grid-template-columns: 1fr;
    row-gap: 34px;
  }

  .logo-col {
    transform: none;
  }

  .auth-col {
    transform: translateY(18px);
  }

  .panel.is-revealed .logo-col {
    transform: none;
  }

  .panel.is-revealed .auth-col {
    transform: translateY(0);
  }

  .panel-logo {
    width: clamp(170px, 34vw, 230px);
  }
}

/* Responsive adjustment for small screens */
@media (max-width: 640px) {
  .button-group {
    flex-direction: column;
  }

  .panel {
    padding: 48px 20px 44px;
    border-radius: 24px 24px 0 0;
  }

  .auth-card h2 {
    margin-bottom: 30px;
  }

  .placard-btn {
    min-height: 56px;
    font-size: 0.86rem;
  }
}

/* The hamburger is the only link control on phones; it stays hidden on wider screens. */
.login-menu-toggle {
  display: none;
}

/* ---------- MOBILE: hamburger links, no globe ----------
   The blue strip is too short for the full row on a phone, so the links move into a
   dropdown opened from the top-left and the decorative globe is dropped entirely. */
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
  .logo-col,
  .auth-col {
    transition: none;
    transform: none;
    opacity: 1;
  }

  .panel.is-revealed .logo-col,
  .panel.is-revealed .auth-col {
    transform: none;
  }

  .page-note {
    -webkit-mask-image: none;
    mask-image: none;
  }

  .login-links-inner {
    -webkit-mask-image: none;
    mask-image: none;
  }

  .panel.is-revealed .page-note {
    animation: none;
  }

  .login-links.is-revealed .login-links-inner {
    animation: none;
  }

  .globe-spin {
    animation: none;
  }
}

</style>
