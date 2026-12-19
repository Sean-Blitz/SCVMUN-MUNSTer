<template>
  <div class="section-card program-section-card">
    <div class="card-header-action">
      <h2>{{ heading }}</h2>
    </div>
    <p class="section-desc">
      This is one text box on the Event Program page. It can hold text on its own, or an
      image above and/or below the text.
    </p>

    <div class="field-pair">
      <label class="field-label">Section heading</label>
      <input
        v-model="section.title"
        class="text-input"
        type="text"
        aria-label="Section heading"
      />
    </div>

    <ProgramImageField
      v-model:image="section.topImage"
      label="Image at the top of the box"
      :suggestion="imageSuggestion"
      :persisted="isPersisted(section.topImage)"
    />

    <div class="field-pair">
      <label class="field-label">Text</label>
      <textarea
        v-model="section.body"
        class="text-input program-textarea"
        rows="9"
        aria-label="Section text"
      ></textarea>
    </div>

    <ProgramMembersEditor
      v-if="supportsMembers"
      v-model:members="section.members"
      :heading="membersHeading"
      :add-label="membersAddLabel"
    />

    <ProgramImageField
      v-model:image="section.bottomImage"
      label="Image at the bottom of the box"
      :suggestion="imageSuggestion"
      :persisted="isPersisted(section.bottomImage)"
    />
  </div>
</template>

<script setup>
import { computed } from 'vue'
import ProgramImageField from './ProgramImageField.vue'
import ProgramMembersEditor from './ProgramMembersEditor.vue'

const props = defineProps({
  heading: { type: String, required: true },
  section: { type: Object, required: true },
  supportsMembers: { type: Boolean, default: false },
  savedImageIds: { type: Array, default: () => [] },
  membersHeading: { type: String, default: 'List entries' },
  membersAddLabel: { type: String, default: 'Add entry' },
  imageSuggestion: {
    type: String,
    default:
      'Suggested: 1600 × 900 px, JPG/PNG/WebP, up to 5 MB. Smaller images load faster on mobile.'
  }
})

const persistedIds = computed(() => new Set(props.savedImageIds || []))
const isPersisted = (image) => Boolean(image?.id && persistedIds.value.has(image.id))
</script>

<style scoped>
.program-textarea {
  min-height: 150px;
  resize: vertical;
}
</style>
