<template>
  <div class="downtime-strip">
    <div class="strip-scroll">
      <div class="strip-content">
        <div
          class="strip-track"
          role="group"
          :aria-label="`Daily downtime for the last ${days.length} days`"
          @click.self="clearActive"
        >
          <button
            v-for="(day, index) in days"
            :key="day.key"
            :ref="(element) => setBlockRef(element, index)"
            type="button"
            class="day-block"
            :class="[`level-${day.level}`, { 'is-active': shownIndex === index }]"
            :aria-label="dayAriaLabel(day)"
            :aria-describedby="shownIndex === index ? 'downtime-day-tooltip' : undefined"
            data-downtime-block
            @pointerenter="onPointerEnter(index, $event)"
            @pointerleave="onPointerLeave($event)"
            @focus="onFocus(index)"
            @blur="onBlur"
            @click="togglePin(index)"
            @keydown.escape="clearActive"
          ></button>
        </div>

        <div v-if="days.length" class="strip-axis" aria-hidden="true">
          <span>{{ formatShortDate(days[0].start) }}</span>
          <span>{{ formatShortDate(days[days.length - 1].start) }}</span>
        </div>
      </div>
    </div>

    <div class="strip-legend" role="group" aria-label="Downtime severity">
      <span class="legend-item">
        <span class="legend-swatch level-0" aria-hidden="true"></span>
        None
      </span>
      <span
        v-for="band in SEVERITY_BANDS"
        :key="band.level"
        class="legend-item"
      >
        <span class="legend-swatch" :class="`level-${band.level}`" aria-hidden="true"></span>
        {{ band.label }}
      </span>
    </div>

    <Teleport to="body">
      <div
        v-if="activeDay"
        id="downtime-day-tooltip"
        ref="tooltipEl"
        class="downtime-tooltip"
        :class="{ 'is-visible': tooltipVisible }"
        :style="tooltipStyle"
        role="tooltip"
      >
        <p class="tooltip-date">{{ formatDayLabel(activeDay.start) }}</p>
        <p v-if="activeDay.segments.length === 0" class="tooltip-empty">
          No detected downtime
        </p>
        <ul v-else class="tooltip-events">
          <li
            v-for="segment in activeDay.segments"
            :key="`${segment.id}-${segment.start}`"
            class="tooltip-event"
          >
            <span class="tooltip-time">{{ formatSegmentRange(activeDay, segment) }}</span>
            <span class="tooltip-duration">{{ formatDuration(segment.durationMs) }}</span>
            <span v-if="segment.reason" class="tooltip-reason">
              {{ reasonLabel(segment.reason) }}
            </span>
          </li>
        </ul>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  SEVERITY_BANDS,
  formatDayLabel,
  formatDuration,
  formatSegmentRange,
  formatShortDate
} from '@/utils/downtime'

const props = defineProps({
  days: { type: Array, required: true }
})

const activeIndex = ref(null)
const pinned = ref(false)
const blockEls = ref([])
const tooltipEl = ref(null)
const tooltipVisible = ref(false)
const tooltipStyle = ref({})
let positionToken = 0

const shownIndex = computed(() => activeIndex.value)
const activeDay = computed(() => {
  if (shownIndex.value === null) return null
  return props.days[shownIndex.value] ?? null
})

const setBlockRef = (element, index) => {
  if (element) blockEls.value[index] = element
  else delete blockEls.value[index]
}

const reasonLabel = (reason) => {
  const text = String(reason || '').trim()
  return text ? `${text[0].toUpperCase()}${text.slice(1)}` : ''
}

const dayAriaLabel = (day) => {
  const date = formatDayLabel(day.start)
  if (day.segments.length === 0) return `${date}: No detected downtime`
  return `${date}: ${formatDuration(day.downtimeMs)} of detected downtime`
}

const clearActive = () => {
  pinned.value = false
  activeIndex.value = null
}

const positionTooltip = () => {
  const target = shownIndex.value === null ? null : blockEls.value[shownIndex.value]
  const tooltip = tooltipEl.value
  if (!target || !tooltip) return

  const targetRect = target.getBoundingClientRect()
  const tooltipRect = tooltip.getBoundingClientRect()
  const margin = 12
  const gap = 10

  let left = targetRect.left + targetRect.width / 2 - tooltipRect.width / 2
  left = Math.min(Math.max(left, margin), window.innerWidth - tooltipRect.width - margin)

  let top = targetRect.top - tooltipRect.height - gap
  if (top < margin) top = targetRect.bottom + gap
  top = Math.min(top, window.innerHeight - tooltipRect.height - margin)

  tooltipStyle.value = {
    left: `${left}px`,
    top: `${Math.max(top, margin)}px`
  }
}

const refreshTooltip = async () => {
  const token = ++positionToken
  tooltipVisible.value = false
  if (shownIndex.value === null) return

  await nextTick()
  if (token !== positionToken || shownIndex.value === null) return
  positionTooltip()
  tooltipVisible.value = true
}

const onPointerEnter = (index, event) => {
  if (event.pointerType === 'touch' || pinned.value) return
  activeIndex.value = index
}

const onPointerLeave = (event) => {
  if (event.pointerType === 'touch' || pinned.value) return
  activeIndex.value = null
}

const onFocus = (index) => {
  pinned.value = false
  activeIndex.value = index
}

const onBlur = () => {
  if (!pinned.value) activeIndex.value = null
}

const togglePin = (index) => {
  if (pinned.value && activeIndex.value === index) {
    clearActive()
    return
  }
  pinned.value = true
  activeIndex.value = index
}

const closeWhenOutside = (event) => {
  if (activeIndex.value === null) return
  const target = event.target
  if (target instanceof Element && target.closest('[data-downtime-block]')) return
  clearActive()
}

const closeOnEscape = (event) => {
  if (event.key === 'Escape' && activeIndex.value !== null) clearActive()
}

watch(shownIndex, refreshTooltip, { flush: 'post' })

onMounted(() => {
  document.addEventListener('pointerdown', closeWhenOutside)
  document.addEventListener('keydown', closeOnEscape)
  window.addEventListener('resize', positionTooltip)
  window.addEventListener('scroll', positionTooltip, true)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', closeWhenOutside)
  document.removeEventListener('keydown', closeOnEscape)
  window.removeEventListener('resize', positionTooltip)
  window.removeEventListener('scroll', positionTooltip, true)
})
</script>

<style scoped>
.downtime-strip {
  position: relative;
  width: 100%;
}

.strip-scroll {
  width: 100%;
}

.strip-content {
  width: 100%;
}

.strip-track {
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: minmax(0, 1fr);
  gap: 4px;
  padding: 4px 2px;
}

.day-block {
  height: clamp(28px, 3.3vw, 36px);
  min-width: 0;
  padding: 0;
  border: 1px solid rgba(3, 4, 94, 0.15);
  border-radius: 6px;
  background-color: var(--block-color);
  cursor: pointer;
  transition:
    transform 0.18s ease,
    box-shadow 0.18s ease,
    filter 0.18s ease;
}

.day-block:hover,
.day-block.is-active {
  transform: translateY(-2px);
  filter: saturate(1.08);
  box-shadow: 0 5px 10px -7px rgba(3, 4, 94, 0.65);
}

.day-block:focus-visible {
  outline: 2px solid #009ddb;
  outline-offset: 3px;
}

.level-0 {
  --block-color: #4d9468;
}

.level-1 {
  --block-color: #f4e18a;
}

.level-2 {
  --block-color: #efd04f;
}

.level-3 {
  --block-color: #eeb03e;
}

.level-4 {
  --block-color: #e16f35;
}

.level-5 {
  --block-color: #bd3b32;
}

.strip-axis {
  display: flex;
  justify-content: space-between;
  margin-top: 7px;
  color: var(--ink-faint);
  font-size: 0.8rem;
  letter-spacing: 0.02em;
}

.strip-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 14px;
  margin-top: 20px;
  color: var(--ink-soft);
  font-size: 0.82rem;
  line-height: 1.3;
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
}

.legend-swatch {
  width: 11px;
  height: 11px;
  border: 1px solid rgba(3, 4, 94, 0.16);
  border-radius: 3px;
  background-color: var(--block-color);
}

.downtime-tooltip {
  position: fixed;
  z-index: 9000;
  width: max-content;
  max-width: min(330px, calc(100vw - 24px));
  padding: 14px 16px 15px;
  border: 1px solid rgba(232, 198, 4, 0.38);
  border-radius: 4px;
  background-color: #03045e;
  color: #fbf7ea;
  font-family: var(--font-ui);
  box-shadow: 0 24px 48px -22px rgba(0, 0, 0, 0.75);
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.14s ease;
}

.downtime-tooltip.is-visible {
  opacity: 1;
}

.tooltip-date {
  margin: 0 0 7px;
  color: #e8c604;
  font-family: var(--font-serif);
  font-size: 0.95rem;
  line-height: 1.35;
}

.tooltip-empty {
  margin: 0;
  color: #d9f0d9;
  font-size: 0.92rem;
  line-height: 1.45;
}

.tooltip-events {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.tooltip-event {
  display: grid;
  grid-template-columns: 1fr auto;
  column-gap: 12px;
  row-gap: 1px;
  padding-top: 8px;
  border-top: 1px solid rgba(251, 247, 234, 0.16);
  font-size: 0.9rem;
  line-height: 1.4;
}

.tooltip-event:first-child {
  padding-top: 0;
  border-top: none;
}

.tooltip-time {
  font-weight: 600;
}

.tooltip-duration {
  color: rgba(251, 247, 234, 0.8);
  white-space: nowrap;
}

.tooltip-reason {
  grid-column: 1 / -1;
  color: rgba(251, 247, 234, 0.58);
  font-size: 0.76rem;
  letter-spacing: 0.035em;
}

@media (max-width: 720px) {
  .strip-scroll {
    overflow-x: auto;
    overscroll-behavior-x: contain;
    scrollbar-width: thin;
  }

  .strip-track {
    grid-auto-columns: 22px;
    min-width: max-content;
  }

  .strip-content {
    width: max-content;
    min-width: 100%;
  }

  .downtime-strip {
    margin-right: -2px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .day-block,
  .downtime-tooltip {
    transition: none;
  }

  .day-block:hover,
  .day-block.is-active {
    transform: none;
  }
}
</style>
