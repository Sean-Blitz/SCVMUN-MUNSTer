<template>
  <div class="page-container" ref="pageEl">
    <!-- INTRO: the wordmark gathers itself, pinned while the page scrolls -->
    <section class="intro-stage">
      <div class="intro-pin">
        <h1 class="wordmark" aria-label="SCVMUN Homepage">
          <span
            v-for="(glyph, index) in glyphs"
            :key="index"
            class="glyph"
            :style="glyph.style"
            aria-hidden="true"
          ><span class="glyph-ink">{{ glyph.char }}</span></span>
        </h1>

        <div class="scroll-hint" aria-hidden="true">
          <span class="scroll-hint-text">Scroll to sign in</span>
          <span class="scroll-cue"></span>
        </div>
      </div>
    </section>

    <main class="panel">
      <div class="auth-card">
        <img
          src="@/assets/logo-mark.png"
          alt="SCVMUN Logo"
          class="panel-logo"
        />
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
            <SoapBubbleButton
              class="btn-glass btn-glass-primary"
              :disabled="isLoading || captchaPending"
              :material="loginMaterial"
              :backdrop="pageEl"
              @click="handleLogin"
            >
              Log In
            </SoapBubbleButton>

            <SoapBubbleButton
              class="btn-glass"
              :disabled="isLoading || captchaPending"
              :material="registerMaterial"
              :backdrop="pageEl"
              @click="handleRegister"
            >
              First-Time Register
            </SoapBubbleButton>
          </div>
        </form>

        <p class="registration-note">
          If this is your first time, enter your access code and choose a password, then press
          <strong>First-Time Register</strong>. Use the same code and password to log in from
          then on.
        </p>

        <p class="forgot-password">
          Forgot your password? Email sg@scvmun.com and we will reset it.
        </p>
      </div>

      <p class="page-note">
        Your access code is personal, so please do not share it with other delegates. If you do
        not have one yet, ask your advisor.
      </p>
    </main>

    <!-- Black specks: fixed above everything, so they cross onto the panel as it rises
         and fade out instead of disappearing behind it. -->
    <div class="specks" aria-hidden="true">
      <span
        v-for="(speck, index) in specks"
        :key="index"
        class="speck"
        :style="speck.orbit"
      >
        <span class="speck-dot"></span>
      </span>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { getHomeRouteForRole } from '@/router'
import apiClient from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'
import SoapBubbleButton from '@/components/soap-bubble/SoapBubbleButton.vue'

const router = useRouter()
const authStore = useAuthStore()
const toastStore = useToastStore()

// Unified reactive state for both actions
const userHash = ref('')
const userPassword = ref('')
const isLoading = ref(false)

// Soap-bubble material: the approved light-glass preset (the page is white) plus the
// catalogue preview's lighting and reflection settings.
const bubbleGlass = {
  glass: 0.95,
  iridescence: 0.5,
  filmScale: 4.85,
  oilOpacity: 1,
  oilCoverage: 0.73,
  oilEdge: 18,
  oilEdgeFade: 2.33,
  clearCenter: 0.57,
  thickness: 480,
  drainage: 0.35,
  swirl: 0.5,
  reflectivity: 1.3,
  refraction: 0.15,
  dispersion: 1,
  bevel: 14,
  environment: 'soft',
  // Upright outer window, inverted inner reflection, no glint, no twin window.
  windowLength: 1.3,
  windowMargin: 0.85,
  windowBend: 0.75,
  windowSize: 0.75,
  windowWidth: 0.8,
  windowGradient: 0.96,
  windowHead: 0.7,
  windowTail: 0.6,
  glintSize: 1.65,
  glintIntensity: 0,
  glintDistance: -0.45,
  glintHeight: 0.65,
  windowIntensity: 0.85,
  windowTwin: false,
  bottomShadeColor: '#ffffff'
}

// Log In carries the primary weight by tinting the same film navy; Register stays clear.
const loginMaterial = { ...bubbleGlass, tint: '#03045e', opacity: 0.82 }
const registerMaterial = { ...bubbleGlass }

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

// ---------- Intro animation (presentation only) ----------
// The wordmark condenses out of the dark when the page loads, then breaks apart again as
// it scrolls. Scroll progress is written straight to a CSS custom property (`--p`) so the
// animation never re-renders Vue.
const TITLE = 'SCVMUN MUNSTer'
const pageEl = ref(null)

const prefersReducedMotion = () =>
  typeof window !== 'undefined' &&
  !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

// Each glyph gets its own entry offset and its own drift, so the word gathers from loose
// pieces rather than appearing as one block - and later shatters the same way.
const glyphs = TITLE.split('').map((char, index) => {
  const center = (TITLE.length - 1) / 2
  // Letters begin further out from the middle and a little low, so the word condenses
  // inward instead of appearing letter by letter.
  const spread = (index - center) * (10 + Math.random() * 10)
  const lift = 22 + Math.random() * 50

  return {
    char: char === ' ' ? '\u00A0' : char,
    style: {
      // Where the glyph starts before it settles into the word.
      '--ix': `${spread.toFixed(1)}px`,
      '--iy': `${lift.toFixed(1)}px`,
      '--irot': `${((Math.random() - 0.5) * 14).toFixed(1)}deg`,
      '--iblur': `${(6 + Math.random() * 6).toFixed(1)}px`,
      // The whole word arrives at once, with only a breath of jitter between glyphs.
      '--idelay': `${(Math.random() * 0.14).toFixed(2)}s`,

      // Drift used by the scroll breakup.
      '--dx': `${((Math.random() - 0.5) * 280).toFixed(1)}px`,
      '--dy': `${((Math.random() - 0.15) * 240).toFixed(1)}px`,
      '--rot': `${((Math.random() - 0.5) * 110).toFixed(1)}deg`,
      '--lag': (0.6 + Math.random() * 0.7).toFixed(2),
      '--blur': (1 + Math.random() * 3).toFixed(2)
    }
  }
})

// 56 specks in two loose bands: the inner ring reads as grit breaking off the title,
// the outer one widens the burst across the screen. Radii are in `vmin` so the ring
// closes on any window: the furthest speck sits at 36vmin, which even after the
// 1.25x spread at full progress stays inside half the viewport and never clips.
const SPECK_COUNT = 56
const specks = Array.from({ length: SPECK_COUNT }, (_, index) => {
  const angle = (index / SPECK_COUNT) * Math.PI * 2 + Math.random() * 0.4
  const radius = index % 3 === 0 ? 24 + Math.random() * 12 : 8 + Math.random() * 14
  return {
    orbit: {
      '--sx': `${(Math.cos(angle) * radius).toFixed(2)}vmin`,
      '--sy': `${(Math.sin(angle) * radius).toFixed(2)}vmin`,
      '--size': `${(2 + Math.random() * 4.5).toFixed(1)}px`,
      '--dur': `${(7 + Math.random() * 9).toFixed(2)}s`,
      '--delay': `${(-Math.random() * 9).toFixed(2)}s`
    }
  }
})

let scrollFrame = 0

const paintProgress = () => {
  scrollFrame = 0
  const page = pageEl.value
  if (!page) return
  const viewport = window.innerHeight || 1
  const progress = Math.min(1, Math.max(0, window.scrollY / (viewport * 0.55)))
  page.style.setProperty('--p', progress.toFixed(4))
}

// One rAF-coalesced handler: scroll fires far more often than frames.
const onScroll = () => {
  if (!scrollFrame) scrollFrame = requestAnimationFrame(paintProgress)
}

onMounted(() => {
  if (prefersReducedMotion()) return

  paintProgress()
  window.addEventListener('scroll', onScroll, { passive: true })
  window.addEventListener('resize', onScroll)
})

onBeforeUnmount(() => {
  if (scrollFrame) cancelAnimationFrame(scrollFrame)
  window.removeEventListener('scroll', onScroll)
  window.removeEventListener('resize', onScroll)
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
  --p: 0; /* scroll progress 0 -> 1, written by the scroll handler */
  /* SCVMUN palette: a navy stage with a paper sheet rising over it. The wordmark and
     its dust are cream and gold on navy; everything on the sheet is navy ink on paper,
     ruled in gold. */
  --surface: #03045e;
  --stage-deep: #020340;
  --surface-raised: #fbf7ea;
  --ink: #03045e;
  --ink-soft: rgba(3, 4, 94, 0.72);
  --ink-faint: rgba(3, 4, 94, 0.5);
  --intro-ink: #f7efd8;
  --intro-ink-soft: rgba(247, 239, 216, 0.68);
  --rule: rgba(232, 198, 4, 0.7);
  --rule-faint: rgba(3, 4, 94, 0.12);
  --gold: #e8c604;
  min-height: 100vh;
  background-color: var(--surface);
  background-image: radial-gradient(ellipse at 50% 0%, #0a136e 0%, var(--surface) 55%, var(--stage-deep) 100%);
  color: var(--intro-ink);
  font-family: var(--font-ui);
}

/* ---------- INTRO: the pinned typing stage ---------- */
.intro-stage {
  position: relative;
  height: 160vh;
}

.intro-pin {
  position: sticky;
  top: 0;
  z-index: 1;
  height: 100vh;
  height: 100svh;
  display: grid;
  place-items: center;
  overflow: hidden;
  padding: 0 24px;
}

.wordmark {
  margin: 0;
  display: inline-flex;
  flex-wrap: wrap;
  justify-content: center;
  font-family: var(--font-display);
  font-size: clamp(2.05rem, 6.9vw, 4.9rem);
  font-weight: 400;
  line-height: 1.25;
  letter-spacing: 0.02em;
  text-align: center;
  color: var(--intro-ink);
  --in-scale: 1;
  --in-blur: 1;
  animation: wordmark-bloom 2s ease-out both;
}

/* A short gold bloom as the last letters settle into place. */
@keyframes wordmark-bloom {
  0%, 40% { text-shadow: 0 0 26px rgba(232, 198, 4, 0); }
  62% { text-shadow: 0 0 26px rgba(232, 198, 4, 0.28); }
  100% { text-shadow: 0 0 26px rgba(232, 198, 4, 0); }
}

/* Each character is its own piece: it arrives from a loose offset on load, then drifts
   off, spins, blurs and fades with `--p` as the page scrolls. */
.glyph {
  display: inline-block;
  will-change: transform, opacity, filter;
  transform:
    translate3d(
      calc(var(--dx) * var(--p) * var(--lag)),
      calc(var(--dy) * var(--p) * var(--lag)),
      0
    )
    rotate(calc(var(--rot) * var(--p) * var(--lag)))
    scale(calc(1 - 0.18 * var(--p)));
  opacity: calc(1 - var(--p) * 1.2);
  filter: blur(calc(var(--p) * var(--blur) * 1px));
}

/* The load-in lives on an inner span so it cannot fight the scroll transform above.
   `backwards` holds the scattered start state through the stagger, then hands the
   glyph back to the plain inline layout once it has landed. */
.glyph-ink {
  display: inline-block;
  animation: glyph-settle 0.9s cubic-bezier(0.22, 0.61, 0.36, 1) backwards;
  animation-delay: var(--idelay);
  will-change: transform, opacity, filter;
}

@keyframes glyph-settle {
  0% {
    opacity: 0;
    transform:
      translate3d(calc(var(--ix) * var(--in-scale)), calc(var(--iy) * var(--in-scale)), 0)
      rotate(var(--irot)) scale(0.84);
    filter: blur(calc(var(--iblur) * var(--in-blur)));
  }
  55% { opacity: 0.85; }
  100% {
    opacity: 1;
    transform: translate3d(0, 0, 0) rotate(0deg) scale(1);
    filter: blur(0);
  }
}

/* Black specks orbiting the wordmark. Fixed and above the panel (z-index 3), so they
   travel over the rising sheet rather than being painted out by it. */
.specks {
  position: fixed;
  inset: 0;
  z-index: 3;
  pointer-events: none;
  overflow: hidden;
}

.speck {
  position: absolute;
  top: 50%;
  left: 50%;
  width: 0;
  height: 0;
  animation: orbit var(--dur) linear infinite;
  animation-delay: var(--delay);
  will-change: transform;
}

.speck-dot {
  position: absolute;
  width: var(--size);
  height: var(--size);
  border-radius: 50%;
  background-color: var(--gold);
  transform:
    translate3d(
      calc(var(--sx) * (0.35 + var(--p) * 0.9)),
      calc(var(--sy) * (0.35 + var(--p) * 0.9)),
      0
    )
    scale(calc(0.5 + var(--p) * 1.1));
  /* Fade in as the title starts to break, then fade back out over the last 60% of the
     scroll, so the specks dissolve instead of lingering over the form. */
  opacity: calc(min(1, var(--p) * 2.6) * (1 - max(0, var(--p) - 0.4) * 1.6667));
}

@keyframes orbit {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

/* The cue sits centred at the foot of the pinned stage and lifts away with the
   title: the whole block shares one `--p` fade, so the words go with the arrow. */
.scroll-hint {
  position: absolute;
  bottom: 32px;
  left: 50%;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  transform: translateX(-50%);
  opacity: calc(0.95 - var(--p) * 3);
  pointer-events: none;
}

.scroll-hint-text {
  font-family: var(--font-display);
  font-size: 0.82rem;
  line-height: 1;
  letter-spacing: 0.26em;
  /* Trailing tracking would push the label off-centre against the arrow. */
  text-indent: 0.26em;
  text-transform: uppercase;
  white-space: nowrap;
  color: var(--intro-ink-soft);
}

.scroll-cue {
  width: 12px;
  height: 12px;
  border-right: 1.5px solid var(--intro-ink-soft);
  border-bottom: 1.5px solid var(--intro-ink-soft);
  transform: rotate(45deg);
  animation: cue-bob 1.9s ease-in-out infinite;
}

@keyframes cue-bob {
  0%, 100% { transform: rotate(45deg) translate(0, 0); }
  50% { transform: rotate(45deg) translate(4px, 4px); }
}

/* ---------- PANEL: the account access card, rising over the intro ---------- */
.panel {
  position: relative;
  z-index: 2;
  margin-top: -50vh;
  /* No `min-height: 100vh`: a full screen of forced height was pushing the foot
     note below the fold. The sheet now ends with its content. */
  padding: 84px 24px 56px;
  background-color: var(--surface-raised);
  color: var(--ink);
  border-top: 2px solid var(--gold);
  border-radius: 32px 32px 0 0;
  /* The paper sheet lifts off the navy stage: a navy shadow and a gold rule read the
     edge without tinting the type. */
  box-shadow: 0 -22px 70px rgba(2, 3, 64, 0.45);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.panel-logo {
  position: relative;
  z-index: 1;
  display: block;
  width: 104px;
  height: auto;
  margin: 0 auto 30px;
  filter: drop-shadow(0 6px 14px rgba(3, 4, 94, 0.18));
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
  font-size: 0.9rem;
  font-weight: 400;
  text-transform: uppercase;
  text-align: center;
  letter-spacing: var(--tracking);
  /* Same correction as .scroll-hint-text above. */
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

/* Bubble buttons: layout and label only. The film, its wobble and its press
   squash are drawn by the soap-bubble renderer on the button's own canvas. */
.btn-glass {
  flex: 1;
  min-height: 60px;
  padding: 0 26px;
  font-size: 1.03rem;
  letter-spacing: 0.02em;
  color: var(--ink);
}

.btn-glass-primary {
  color: #ffffff;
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

  .panel-logo {
    width: 82px;
  }

  .wordmark {
    font-size: clamp(1.7rem, 9.2vw, 2.7rem);
    --in-scale: 0.45;
    --in-blur: 0.5;
  }

  .auth-card h2 {
    margin-bottom: 30px;
  }

  .btn-glass {
    min-height: 56px;
    font-size: 1rem;
  }
}

/* Motion is decoration here: drop to the static layout when it is not wanted. */
@media (prefers-reduced-motion: reduce) {
  .intro-stage {
    height: 100vh;
  }

  .intro-pin {
    position: relative;
    height: auto;
    min-height: 100vh;
  }

  .wordmark,
  .glyph,
  .glyph-ink {
    animation: none;
    opacity: 1;
    filter: none;
    transform: none;
  }

  .speck,
  .scroll-hint {
    display: none;
  }

  .panel {
    margin-top: 0;
  }
}
</style>
