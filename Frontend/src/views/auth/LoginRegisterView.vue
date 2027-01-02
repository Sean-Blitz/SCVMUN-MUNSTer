<template>
  <!-- The blue strip, globe and cream panel are owned by PublicAuthLayout. Only the
       sign-in stage and its footer content live here, so Site Status can replace the
       whole cream section without redrawing the frame. -->
  <div class="auth-stage" :class="{ 'is-revealed': revealed }">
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

  <p
    class="page-note"
    :class="{ 'is-revealed': revealed }"
    :inert="!revealed"
    :aria-hidden="!revealed"
  >
    Your access code is personal, so please do not share it with other delegates. If you do
    not have one yet, ask your advisor.
  </p>

  <RouterLink
    :to="{ name: 'site-status' }"
    class="site-status-link"
    :class="{ 'is-revealed': revealed }"
    :inert="!revealed"
    :aria-hidden="!revealed"
  >
    Site status
  </RouterLink>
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

defineProps({
  revealed: { type: Boolean, default: false }
})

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

// The shell owns the page-load reveal; this component still needs the motion preference so
// its flag carousel can hold still for anyone who asked for reduced motion.
const prefersReducedMotion = () =>
  typeof window !== 'undefined' &&
  !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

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

.auth-stage.is-revealed .logo-col {
  transform: translateX(0);
}

.auth-stage.is-revealed .auth-col {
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

.page-note.is-revealed {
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

/* Small utility link in the bottom-right corner of the cream sheet. It lives in the panel's
   bottom padding, so it never pushes the sign-in stage or the access-code note around. */
.site-status-link {
  position: absolute;
  right: clamp(20px, 3vw, 32px);
  bottom: 18px;
  z-index: 2;
  padding: 3px 0;
  color: var(--ink-faint);
  font-size: 0.86rem;
  letter-spacing: 0.02em;
  text-decoration: underline;
  text-decoration-color: rgba(3, 4, 94, 0.25);
  text-underline-offset: 3px;
  opacity: 0;
  transform: translateY(4px);
  transition:
    opacity 0.4s ease,
    transform 0.4s ease,
    color 0.2s ease,
    text-decoration-color 0.2s ease;
}

.site-status-link.is-revealed {
  opacity: 1;
  transform: none;
}

.site-status-link:hover {
  color: var(--ink);
  text-decoration-color: currentColor;
}

.site-status-link:focus-visible {
  outline: 2px solid #009ddb;
  outline-offset: 3px;
  border-radius: 3px;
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

  .auth-stage.is-revealed .logo-col {
    transform: none;
  }

  .auth-stage.is-revealed .auth-col {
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

  .auth-card h2 {
    margin-bottom: 30px;
  }

  .placard-btn {
    min-height: 56px;
    font-size: 0.86rem;
  }

  .site-status-link {
    right: 20px;
    bottom: 12px;
    font-size: 0.82rem;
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

  .auth-stage.is-revealed .logo-col,
  .auth-stage.is-revealed .auth-col {
    transform: none;
  }

  .page-note {
    -webkit-mask-image: none;
    mask-image: none;
  }

  .page-note.is-revealed {
    animation: none;
  }

  .site-status-link {
    transition: none;
  }
}

</style>
