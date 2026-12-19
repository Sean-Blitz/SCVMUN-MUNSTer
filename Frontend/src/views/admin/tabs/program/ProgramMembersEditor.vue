<template>
  <div class="program-members">
    <div class="program-list-heading">
      <span class="field-label">{{ heading }}</span>
      <span class="program-list-count">{{ members.length }}/{{ max }}</span>
    </div>

    <p v-if="!members.length" class="program-list-empty">
      No entries yet. Use the button below to add the first one.
    </p>

    <div
      v-for="(member, index) in members"
      :key="index"
      class="program-member-row"
    >
      <div class="program-member-fields">
        <div class="field-pair">
          <label class="field-label">Name</label>
          <input
            class="text-input"
            type="text"
            :value="member.name"
            aria-label="Entry name"
            @input="updateMember(index, 'name', $event.target.value)"
          />
        </div>
        <div class="field-pair">
          <label class="field-label">Role / description</label>
          <input
            class="text-input"
            type="text"
            :value="member.role"
            aria-label="Entry role or description"
            @input="updateMember(index, 'role', $event.target.value)"
          />
        </div>
        <div class="field-pair program-member-note">
          <label class="field-label">Short note (optional)</label>
          <textarea
            class="text-input"
            rows="2"
            :value="member.bio"
            aria-label="Entry short note"
            @input="updateMember(index, 'bio', $event.target.value)"
          ></textarea>
        </div>
      </div>

      <button
        class="btn-icon"
        type="button"
        title="Remove entry"
        @click="removeMember(index)"
      >
        <AppIcon name="close" :size="14" />
      </button>
    </div>

    <div class="row-actions">
      <button
        class="btn-secondary"
        type="button"
        :disabled="members.length >= max"
        @click="addMember"
      >
        + {{ addLabel }}
      </button>
    </div>
  </div>
</template>

<script setup>
import AppIcon from '@/components/AppIcon.vue'

const props = defineProps({
  members: { type: Array, default: () => [] },
  heading: { type: String, default: 'List entries' },
  addLabel: { type: String, default: 'Add entry' },
  max: { type: Number, default: 100 }
})

const emit = defineEmits(['update:members'])

const updateMember = (index, field, value) => {
  emit(
    'update:members',
    props.members.map((member, memberIndex) =>
      memberIndex === index ? { ...member, [field]: value } : member
    )
  )
}

const addMember = () => {
  if (props.members.length >= props.max) return
  emit('update:members', [...props.members, { name: '', role: '', bio: '' }])
}

const removeMember = (index) => {
  emit(
    'update:members',
    props.members.filter((_, memberIndex) => memberIndex !== index)
  )
}
</script>

<style scoped>
.program-members {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}

.program-list-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.program-list-heading .field-label {
  margin: 0;
}

.program-list-count {
  font-size: 0.85rem;
  color: #5b6b7d;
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

.program-member-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  min-width: 0;
  padding: 12px;
  border: 1px solid #e8f0f7;
  border-radius: 6px;
  background-color: #fbfdff;
}

.program-member-fields {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  min-width: 0;
}

.program-member-fields .field-label {
  margin: 0;
}

.program-member-note {
  grid-column: 1 / -1;
}

@media (max-width: 640px) {
  .program-member-fields {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
