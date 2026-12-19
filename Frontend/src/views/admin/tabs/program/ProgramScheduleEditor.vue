<template>
  <div class="section-card program-section-card">
    <div class="card-header-action">
      <h2>Schedule</h2>
      <button
        class="btn-secondary"
        type="button"
        :disabled="days.length >= maxDays"
        @click="addDay"
      >
        + Add day
      </button>
    </div>
    <p class="section-desc">
      Each day stacks in the schedule column on the left of the page. Days can have an image
      above or below their items, and the items themselves are an adjustable list.
    </p>
    <p v-if="!days.length" class="empty-state">
      No schedule days yet. Add one to start building the conference schedule.
    </p>

    <div
      v-for="(day, dayIndex) in days"
      :key="dayIndex"
      class="program-day-block"
    >
      <div class="program-day-head">
        <h3>Day {{ dayIndex + 1 }}</h3>
        <button
          class="btn-copy btn-copy-danger"
          type="button"
          @click="removeDay(dayIndex)"
        >
          Remove day
        </button>
      </div>

      <div class="program-two-col">
        <div class="field-pair">
          <label class="field-label">Day title</label>
          <input
            v-model="day.title"
            class="text-input"
            type="text"
            :aria-label="`Day ${dayIndex + 1} title`"
          />
        </div>
        <div class="field-pair">
          <label class="field-label">Date</label>
          <input
            v-model="day.date"
            class="text-input"
            type="text"
            :aria-label="`Day ${dayIndex + 1} date`"
          />
        </div>
      </div>

      <ProgramImageField
        v-model:image="day.topImage"
        :label="`Day ${dayIndex + 1} image at the top`"
        :persisted="isPersisted(day.topImage)"
      />

      <div class="program-schedule-items">
        <div class="program-items-head">
          <h3>Items</h3>
          <button
            class="btn-secondary"
            type="button"
            :disabled="(day.items?.length || 0) >= maxItems"
            @click="addItem(day)"
          >
            + Add item
          </button>
        </div>

        <p v-if="!day.items?.length" class="program-list-empty">
          No items for this day yet.
        </p>

        <div
          v-for="(item, itemIndex) in day.items"
          :key="itemIndex"
          class="program-schedule-row"
        >
          <div class="field-pair">
            <label class="field-label">Time</label>
            <input
              v-model="item.time"
              class="text-input"
              type="text"
              aria-label="Item time"
            />
          </div>
          <div class="field-pair">
            <label class="field-label">Title</label>
            <input
              v-model="item.title"
              class="text-input"
              type="text"
              aria-label="Item title"
            />
          </div>
          <div class="field-pair">
            <label class="field-label">Location</label>
            <input
              v-model="item.location"
              class="text-input"
              type="text"
              aria-label="Item location"
            />
          </div>
          <button
            class="btn-icon"
            type="button"
            title="Remove item"
            @click="removeItem(day, itemIndex)"
          >
            <AppIcon name="close" :size="14" />
          </button>
        </div>
      </div>

      <ProgramImageField
        v-model:image="day.bottomImage"
        :label="`Day ${dayIndex + 1} image at the bottom`"
        :persisted="isPersisted(day.bottomImage)"
      />
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import ProgramImageField from './ProgramImageField.vue'

const props = defineProps({
  days: { type: Array, default: () => [] },
  savedImageIds: { type: Array, default: () => [] },
  maxDays: { type: Number, default: 20 },
  maxItems: { type: Number, default: 100 }
})

const emit = defineEmits(['update:days'])

const persistedIds = computed(() => new Set(props.savedImageIds || []))
const isPersisted = (image) => Boolean(image?.id && persistedIds.value.has(image.id))

const addDay = () => {
  if (props.days.length >= props.maxDays) return
  emit('update:days', [
    ...props.days,
    {
      title: `Day ${props.days.length + 1}`,
      date: '',
      topImage: null,
      bottomImage: null,
      items: []
    }
  ])
}

const removeDay = (index) => {
  const dayNumber = index + 1
  if (!window.confirm(`Remove Day ${dayNumber} and all of its items?`)) return
  emit(
    'update:days',
    props.days.filter((_, dayIndex) => dayIndex !== index)
  )
}

const addItem = (day) => {
  if ((day.items?.length || 0) >= props.maxItems) return
  day.items.push({ time: '', title: '', location: '' })
}

const removeItem = (day, index) => {
  day.items.splice(index, 1)
}
</script>

<style scoped>
.program-day-block {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 14px;
  border: 1px solid #e8f0f7;
  border-radius: 6px;
  background-color: #fbfdff;
}

.program-day-head,
.program-items-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.program-day-head h3,
.program-items-head h3 {
  margin: 0;
}

.program-two-col {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.program-schedule-items {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 12px;
  border-left: 2px solid #e8f0f7;
  margin-left: 2px;
}

.program-schedule-row {
  display: grid;
  grid-template-columns: minmax(80px, 0.7fr) minmax(0, 1.6fr) minmax(0, 1.2fr) auto;
  gap: 10px;
  align-items: end;
}

.program-list-empty {
  margin: 0;
  padding: 12px;
  border: 1px dashed #cfe0ee;
  border-radius: 6px;
  color: #5b6b7d;
  font-size: 0.92rem;
  text-align: center;
}

@media (max-width: 720px) {
  .program-two-col,
  .program-schedule-row {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
