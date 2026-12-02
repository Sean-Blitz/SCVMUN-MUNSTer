<template>
  <div class="waiver-fields">
    <div
      v-for="question in questions"
      :key="question.id"
      :class="['waiver-field', { 'is-wide': question.type === 'long' || (question.label || '').length > 44 }]"
    >
      <label :for="`${idPrefix}-${question.id}`" class="field-label">
        {{ question.label }}
        <span v-if="question.required" class="required-mark" aria-hidden="true">*</span>
        <span v-else class="optional-mark">optional</span>
      </label>

      <textarea
        v-if="question.type === 'long'"
        :id="`${idPrefix}-${question.id}`"
        :value="answers[question.id] || ''"
        :readonly="readonly"
        :disabled="readonly"
        :required="question.required && !readonly"
        :maxlength="LONG_MAX"
        rows="4"
        class="field-input field-textarea"
        @input="setAnswer(question.id, $event.target.value)"
      ></textarea>
      <input
        v-else
        :id="`${idPrefix}-${question.id}`"
        :value="answers[question.id] || ''"
        :readonly="readonly"
        :disabled="readonly"
        :required="question.required && !readonly"
        :maxlength="SHORT_MAX"
        type="text"
        class="field-input"
        @input="setAnswer(question.id, $event.target.value)"
      />

      <span v-if="!readonly && question.type === 'long'" class="field-counter">
        {{ (answers[question.id] || '').length }} / {{ LONG_MAX }}
      </span>
    </div>
  </div>
</template>

<script setup>
// One renderer for the signer form and the admin preview, so the two cannot drift.
import { computed } from 'vue'

const props = defineProps({
  questions: { type: Array, default: () => [] },
  modelValue: { type: Object, default: () => ({}) },
  readonly: { type: Boolean, default: false },
  idPrefix: { type: String, default: 'q' }
})

const emit = defineEmits(['update:modelValue'])

const SHORT_MAX = 2000
const LONG_MAX = 20000

const answers = computed(() => props.modelValue || {})

function setAnswer(id, value) {
  emit('update:modelValue', { ...(props.modelValue || {}), [id]: value })
}
</script>

<style scoped>
.waiver-fields {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(320px, 100%), 1fr));
  gap: 20px;
}

.waiver-field {
  display: flex;
  flex-direction: column;
  gap: 7px;
  min-width: 0;
}

/* Long-answer fields and long question labels get the full row; the two-column grid can
   then stay scannable without squeezing a question below its readable width. */
.waiver-field.is-wide {
  grid-column: 1 / -1;
}

.field-label {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 8px;
  font-size: 0.9rem;
  font-weight: 600;
  line-height: 1.35;
  color: var(--ink);
}

.required-mark {
  color: #b42318;
}

.optional-mark {
  font-size: 0.68rem;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--muted);
}

/* 16px is deliberate: anything smaller makes iOS zoom on focus and scroll the form. */
.field-input {
  width: 100%;
  box-sizing: border-box;
  padding: 12px 14px;
  border: 1px solid var(--line, #d8dee8);
  border-radius: 10px;
  background-color: #ffffff;
  font-family: inherit;
  font-size: 16px;
  line-height: 1.45;
  color: var(--ink);
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.field-input:focus {
  outline: none;
  border-color: rgb(48 88 190 / 55%);
  box-shadow: 0 0 0 3px rgb(48 88 190 / 12%);
}

.field-input:read-only {
  background-color: #f7f9fc;
  color: var(--ink);
}

.field-textarea {
  min-height: 8rem;
  resize: vertical;
}

.field-counter {
  align-self: flex-end;
  font-size: 0.72rem;
  font-variant-numeric: tabular-nums;
  color: var(--muted);
}

@media (max-width: 640px) {
  .waiver-fields {
    gap: 18px;
  }

  .field-input {
    padding: 13px 14px;
  }
}
</style>
