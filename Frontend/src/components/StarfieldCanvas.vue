<template>
  <canvas ref="canvasEl" class="starfield" aria-hidden="true"></canvas>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'

// Painted sky for the sign-in intro. Everything runs on one rAF loop and a single visible
// canvas (the soft blue light uses a tiny offscreen buffer); scroll progress is read, not
// simulated from wheel velocity, so motion is tied to page position rather than scroll
// speed. No Vue state is touched per frame.
const canvasEl = ref(null)

const props = defineProps({
  // The screensaver is a fixed overlay, so its stars should not inherit scroll speed
  // from whatever page happens to be underneath it.
  scrollDriven: { type: Boolean, default: true }
})

const TAU = Math.PI * 2
const clamp = (value, min, max) => Math.min(max, Math.max(min, value))
const rand = (min, max) => min + Math.random() * (max - min)
// Every meteor shares this heading (down and to the right), with only a hair of variance
// so the whole shower reads as one parallel curtain.
const FALL_ANGLE = 0.34
const fallAngle = () => FALL_ANGLE + rand(-0.025, 0.025)
const INITIAL_DECAY = 6
// Halo radius scales with the smaller screen dimension so a tall phone does not get a
// desktop-sized patch of blue light.
const glowBase = () => Math.min(height, width * 1.5)

let ctx = null
let width = 0
let height = 0
let dpr = 1
let raf = 0
let running = false
let inView = true
let reduced = false
let seeded = false
let elapsed = 0
let lastFrame = 0
let speed = 1
let nextFlash = 0
let slowTarget = 12
let slowStars = []
let fastStars = []
let stillStars = []
let staticStars = []
let sprites = {}
let glowCanvas = null
let glowCtx = null
let resizeObserver = null
let intersectionObserver = null
let laneCursor = 0

// A golden-ratio stepping sequence spreads successive spawns across the full width with
// no two neighbours landing on top of each other.
const nextLane = () => {
  laneCursor = (laneCursor + 0.6180339887498949) % 1
  return (0.02 + laneCursor * 0.96) * width
}

// The blue light is large and soft, so it is painted at a third of the resolution and
// stretched back over the sky. That keeps the bigger halo cheap on high-DPI screens.
const GLOW_SCALE = 0.34

const spriteStop = (ctx2d, offset, color) => ctx2d.addColorStop(offset, color)

function radialSprite(size, stops) {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = size
  const pen = canvas.getContext('2d')
  const gradient = pen.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2)
  stops.forEach(([offset, color]) => spriteStop(gradient, offset, color))
  pen.fillStyle = gradient
  pen.fillRect(0, 0, size, size)
  return canvas
}

function tailSprite() {
  const canvas = document.createElement('canvas')
  canvas.width = 64
  canvas.height = 512
  const pen = canvas.getContext('2d')
  const cx = 32
  const base = 504

  // Wide, faint blue sheath first: this is what lightens the sky around the trail.
  pen.save()
  pen.filter = 'blur(5px)'
  const blue = pen.createLinearGradient(0, base, 0, 0)
  blue.addColorStop(0, 'rgba(60, 104, 255, 0.4)')
  blue.addColorStop(0.35, 'rgba(32, 62, 198, 0.19)')
  blue.addColorStop(1, 'rgba(20, 30, 90, 0)')
  pen.fillStyle = blue
  pen.beginPath()
  pen.moveTo(cx - 9.5, base)
  pen.lineTo(cx - 1, 8)
  pen.lineTo(cx + 1, 8)
  pen.lineTo(cx + 9.5, base)
  pen.closePath()
  pen.fill()
  pen.restore()

  // Slim gold taper, brightest where it meets the head.
  const gold = pen.createLinearGradient(0, base, 0, 0)
  gold.addColorStop(0, 'rgba(255, 248, 208, 0.98)')
  gold.addColorStop(0.1, 'rgba(255, 226, 128, 0.95)')
  gold.addColorStop(0.38, 'rgba(255, 198, 82, 0.6)')
  gold.addColorStop(0.7, 'rgba(255, 178, 54, 0.2)')
  gold.addColorStop(1, 'rgba(255, 170, 40, 0)')
  pen.fillStyle = gold
  pen.beginPath()
  pen.moveTo(cx - 1.5, base)
  pen.lineTo(cx - 0.15, 4)
  pen.lineTo(cx + 0.15, 4)
  pen.lineTo(cx + 1.5, base)
  pen.closePath()
  pen.fill()

  // A hairline core keeps the contrail crisp rather than fuzzy.
  const core = pen.createLinearGradient(0, base, 0, 0)
  core.addColorStop(0, 'rgba(255, 255, 238, 0.95)')
  core.addColorStop(0.22, 'rgba(255, 238, 166, 0.6)')
  core.addColorStop(0.6, 'rgba(255, 214, 110, 0.14)')
  core.addColorStop(1, 'rgba(255, 214, 110, 0)')
  pen.fillStyle = core
  pen.beginPath()
  pen.moveTo(cx - 0.55, base)
  pen.lineTo(cx, 2)
  pen.lineTo(cx + 0.55, base)
  pen.closePath()
  pen.fill()

  return canvas
}

function buildSprites() {
  sprites = {
    halo: radialSprite(256, [
      [0, 'rgba(76, 116, 255, 0.38)'],
      [0.24, 'rgba(46, 84, 226, 0.25)'],
      [0.55, 'rgba(20, 40, 132, 0.105)'],
      [0.82, 'rgba(8, 16, 58, 0.028)'],
      [1, 'rgba(0, 0, 0, 0)']
    ]),
    head: radialSprite(64, [
      [0, 'rgba(255, 255, 246, 1)'],
      [0.16, 'rgba(255, 245, 184, 1)'],
      [0.36, 'rgba(255, 214, 91, 0.92)'],
      [0.66, 'rgba(255, 171, 41, 0.3)'],
      [1, 'rgba(255, 160, 20, 0)']
    ]),
    tail: tailSprite()
  }
}

function makeSlowStar({ initial = false, index = 0, count = 1 } = {}) {
  const angle = fallAngle()
  const driftSpeed = rand(25, 54) * clamp(height / 900, 0.68, 1.12)
  const laneX = nextLane()
  const star = {
    kind: 'slow',
    angle,
    x: laneX,
    y: -rand(10, 40),
    baseVx: Math.sin(angle) * driftSpeed,
    baseVy: Math.cos(angle) * driftSpeed,
    driftSpeed,
    length: clamp(height * rand(0.14, 0.28), 90, 300),
    width: rand(0.55, 0.95),
    alpha: rand(0.58, 0.95),
    halo: clamp(glowBase() * rand(0.16, 0.26), 90, 250),
    twinklePhase: rand(0, TAU),
    twinkleSpeed: rand(0.6, 1.3),
    delay: 0,
    boost: 0,
    boostDecay: 2.4
  }

  if (initial) {
    // The reload shower does not crawl in: each star is aimed at a slot spread down the
    // whole screen, then shot along its parallel line with a very fast, quickly spent
    // impulse. 95% of the trip is done in about half a second before it settles to drift.
    const slot = clamp((index + rand(0.15, 0.85)) / count, 0, 1)
    const targetY = height * (0.16 + slot * 0.68)
    const targetX = laneX
    const startY = -height * rand(0.12, 0.28)
    const distance = (targetY - startY) / Math.cos(angle)

    star.x = targetX - Math.sin(angle) * distance
    star.y = startY
    star.boost = Math.max(1, (distance * INITIAL_DECAY) / driftSpeed)
    star.boostDecay = INITIAL_DECAY
  }

  return star
}

function makeFastStar() {
  const angle = fallAngle()
  const base = rand(950, 1550) * clamp(height / 900, 0.72, 1.08)
  return {
    kind: 'fast',
    angle,
    x: rand(-0.1, 0.6) * width,
    y: rand(-0.18, 0.04) * height,
    baseVx: Math.sin(angle) * base,
    baseVy: Math.cos(angle) * base,
    length: clamp(height * rand(0.28, 0.5), 170, 420),
    width: rand(0.85, 1.3),
    alpha: 1,
    halo: clamp(glowBase() * 0.3, 130, 320),
    twinklePhase: rand(0, TAU),
    twinkleSpeed: rand(0.6, 1.3),
    delay: 0,
    boost: 0,
    boostDecay: 2.4
  }
}

function seed() {
  slowStars = []
  fastStars = []
  stillStars = []
  laneCursor = Math.random()

  slowTarget = clamp(Math.round(width / 115), 10, 18)
  const staticCount = clamp(Math.round((width * height) / 14000), 32, 120)
  const palette = ['#fff8e7', '#ffe4a3', '#d7e4ff']

  staticStars = Array.from({ length: staticCount }, (_, index) => ({
    x: Math.random(),
    y: Math.random(),
    radius: rand(0.7, 2.1),
    alpha: rand(0.38, 0.95),
    phase: rand(0, TAU),
    twinkleSpeed: rand(0.35, 1.1),
    color: palette[index % palette.length]
  }))

  for (let index = 0; index < slowTarget; index += 1) {
    const star = makeSlowStar({ initial: true, index, count: slowTarget })
    // A short stagger gives the reload a quick shower instead of one solid curtain.
    star.delay = index === 0 ? 0 : rand(0.02, 0.28)
    slowStars.push(star)
  }

  nextFlash = rand(4.5, 8.5)
}

function seedStill() {
  stillStars = Array.from({ length: 7 }, () => {
    const star = makeSlowStar()
    star.x = rand(0.05, 0.9) * width
    star.y = rand(0.12, 0.88) * height
    star.delay = 0
    return star
  })
}

function drawSprite(sprite, x, y, size, alpha) {
  ctx.globalAlpha = clamp(alpha, 0, 1)
  ctx.drawImage(sprite, x - size / 2, y - size / 2, size, size)
}

function drawGlowSprite(sprite, x, y, size, alpha) {
  glowCtx.globalAlpha = clamp(alpha, 0, 1)
  glowCtx.drawImage(sprite, x - size / 2, y - size / 2, size, size)
}

function drawGlowStar(star, time) {
  if (star.delay > 0) return

  const flicker =
    star.kind === 'fast' ? 1 : 0.93 + 0.07 * Math.sin(time * star.twinkleSpeed + star.twinklePhase)
  const alpha = clamp(star.alpha * flicker, 0, 1)
  const sin = Math.sin(star.angle)
  const cos = Math.cos(star.angle)
  const trailX = sin * star.length
  const trailY = cos * star.length

  drawGlowSprite(sprites.halo, star.x, star.y, star.halo * 2, alpha * (star.kind === 'fast' ? 0.95 : 0.8))
  drawGlowSprite(
    sprites.halo,
    star.x - trailX * 0.55,
    star.y - trailY * 0.55,
    star.halo * 1.45,
    alpha * 0.43
  )
}

function paintGlow(time, slow, fast) {
  glowCtx.clearRect(0, 0, width, height)
  glowCtx.globalCompositeOperation = 'lighter'
  for (const star of slow) drawGlowStar(star, time)
  for (const star of fast) drawGlowStar(star, time)
  glowCtx.globalAlpha = 1
  glowCtx.globalCompositeOperation = 'source-over'
}

function drawMeteor(star, time) {
  if (star.delay > 0) return

  const flicker =
    star.kind === 'fast' ? 1 : 0.93 + 0.07 * Math.sin(time * star.twinkleSpeed + star.twinklePhase)
  const alpha = clamp(star.alpha * flicker, 0, 1)

  ctx.save()
  ctx.translate(star.x, star.y)
  ctx.rotate(-star.angle)
  ctx.globalAlpha = alpha
  const tailWidth = 64 * (star.width / 1.4)
  ctx.drawImage(sprites.tail, -tailWidth / 2, -star.length, tailWidth, star.length)
  ctx.restore()

  drawSprite(sprites.head, star.x, star.y, 5 + star.width * 9, alpha)
}

function paintStatic(time) {
  for (const star of staticStars) {
    const twinkle = 0.62 + 0.38 * Math.sin(time * star.twinkleSpeed + star.phase)
    const alpha = star.alpha * twinkle
    const x = star.x * width
    const y = star.y * height
    ctx.fillStyle = star.color
    if (star.radius > 1.4) {
      ctx.globalAlpha = alpha * 0.2
      ctx.beginPath()
      ctx.arc(x, y, star.radius * 2.4, 0, TAU)
      ctx.fill()
    }
    ctx.globalAlpha = alpha
    ctx.beginPath()
    ctx.arc(x, y, star.radius, 0, TAU)
    ctx.fill()
  }
  ctx.globalAlpha = 1
}

function drawScene(time) {
  paintGlow(time, slowStars, fastStars)
  ctx.clearRect(0, 0, width, height)
  ctx.globalCompositeOperation = 'lighter'
  ctx.drawImage(glowCanvas, 0, 0, width, height)
  paintStatic(time)
  for (const star of slowStars) drawMeteor(star, time)
  for (const star of fastStars) drawMeteor(star, time)
  ctx.globalAlpha = 1
  ctx.globalCompositeOperation = 'source-over'
}

function drawStill() {
  paintGlow(0, stillStars, [])
  ctx.clearRect(0, 0, width, height)
  ctx.globalCompositeOperation = 'lighter'
  ctx.drawImage(glowCanvas, 0, 0, width, height)
  paintStatic(0)
  for (const star of stillStars) drawMeteor(star, 0)
  ctx.globalAlpha = 1
  ctx.globalCompositeOperation = 'source-over'
}

function retire(star) {
  return !(
    star.y - Math.cos(star.angle) * star.length > height + 80 ||
    star.x - Math.sin(star.angle) * star.length > width + 140
  )
}

function updateStar(star, dt) {
  if (star.delay > 0) {
    star.delay -= dt
    return true
  }

  if (star.boost > 0) {
    star.boost *= Math.exp(-dt * star.boostDecay)
    if (star.boost < 0.01) star.boost = 0
  }

  const velocity = (1 + star.boost) * speed
  star.x += star.baseVx * velocity * dt
  star.y += star.baseVy * velocity * dt
  return retire(star)
}

function update(dt) {
  // Scroll position, not scroll speed. Once the page has moved a little, the same stars
  // fall faster without the timing depending on the user's wheel or trackpad.
  const viewport = window.innerHeight || 1
  const progress = props.scrollDriven ? clamp(window.scrollY / (viewport * 0.55), 0, 1) : 0
  const targetSpeed = 1 + progress * 3.6
  speed += (targetSpeed - speed) * Math.min(1, dt * 6)

  if (elapsed >= nextFlash) {
    nextFlash = elapsed + rand(7, 14)
    fastStars.push(makeFastStar())
  }

  slowStars = slowStars.filter((star) => updateStar(star, dt))
  fastStars = fastStars.filter((star) => updateStar(star, dt))
  // Keep the slow cohort topped up as stars leave the bottom. The gold-ratio lanes mean
  // replacements spread over the full width instead of bunching on one side.
  while (slowStars.length < slowTarget) slowStars.push(makeSlowStar())
}

function frame(now) {
  if (!running) return
  const dt = Math.min(0.05, Math.max(0, (now - lastFrame) / 1000))
  lastFrame = now
  elapsed += dt
  update(dt)
  drawScene(elapsed)
  raf = requestAnimationFrame(frame)
}

function start() {
  if (running || reduced || !inView || document.hidden || !ctx) return
  running = true
  lastFrame = performance.now()
  raf = requestAnimationFrame(frame)
}

function stop() {
  running = false
  if (raf) cancelAnimationFrame(raf)
  raf = 0
}

function resizeCanvas() {
  const canvas = canvasEl.value
  if (!canvas || !ctx) return

  const rect = canvas.getBoundingClientRect()
  if (!rect.width || !rect.height) return

  const nextWidth = Math.round(rect.width)
  const nextHeight = Math.round(rect.height)
  const oldWidth = width
  const oldHeight = height
  const first = !seeded
  const largeChange =
    !first &&
    (Math.abs(nextWidth - oldWidth) > oldWidth * 0.25 ||
      Math.abs(nextHeight - oldHeight) > oldHeight * 0.25)

  width = nextWidth
  height = nextHeight

  // The sky is soft by design, so 1.5x is visually indistinguishable from 2x here and
  // keeps the bigger halos comfortably smooth on high-DPI laptops.
  dpr = Math.min(window.devicePixelRatio || 1, 1.5)
  const pixelWidth = Math.round(width * dpr)
  const pixelHeight = Math.round(height * dpr)
  if (canvas.width !== pixelWidth || canvas.height !== pixelHeight) {
    canvas.width = pixelWidth
    canvas.height = pixelHeight
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

  if (!glowCanvas) {
    glowCanvas = document.createElement('canvas')
    glowCtx = glowCanvas.getContext('2d')
  }
  const glowWidth = Math.max(1, Math.round(width * GLOW_SCALE))
  const glowHeight = Math.max(1, Math.round(height * GLOW_SCALE))
  if (glowCanvas.width !== glowWidth || glowCanvas.height !== glowHeight) {
    glowCanvas.width = glowWidth
    glowCanvas.height = glowHeight
  }
  glowCtx.setTransform(glowWidth / width, 0, 0, glowHeight / height, 0, 0)

  if (first || largeChange) {
    elapsed = 0
    speed = 1
    seeded = true
    seed()
    if (reduced) seedStill()
  }

  if (reduced) drawStill()
}

function onVisibilityChange() {
  if (document.hidden) stop()
  else start()
}

onMounted(() => {
  const canvas = canvasEl.value
  if (!canvas) return

  ctx = canvas.getContext('2d')
  if (!ctx) return

  reduced = !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  buildSprites()

  resizeObserver = new ResizeObserver(resizeCanvas)
  resizeObserver.observe(canvas)
  resizeCanvas()

  if (reduced) return

  intersectionObserver = new IntersectionObserver(
    ([entry]) => {
      inView = entry.isIntersecting
      if (inView) start()
      else stop()
    },
    { threshold: 0.01 }
  )
  intersectionObserver.observe(canvas)
  document.addEventListener('visibilitychange', onVisibilityChange)
  start()
})

onBeforeUnmount(() => {
  stop()
  resizeObserver?.disconnect()
  intersectionObserver?.disconnect()
  document.removeEventListener('visibilitychange', onVisibilityChange)
})
</script>

<style scoped>
.starfield {
  position: absolute;
  inset: 0;
  z-index: 0;
  display: block;
  width: 100%;
  height: 100%;
  pointer-events: none;
  background-color: #01020a;
}
</style>
