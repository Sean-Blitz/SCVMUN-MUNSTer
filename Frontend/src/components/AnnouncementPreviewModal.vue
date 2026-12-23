<template>
  <AnnouncementModalShell close-on-escape @close="$emit('close')">
    <div class="preview-wrap">
      <div class="preview-controls">
        <span>Admin preview</span>
        <button type="button" @click="phoneWidth = !phoneWidth">
          {{ phoneWidth ? 'Desktop width' : 'Phone width' }}
        </button>
      </div>
      <AnnouncementViewer
        :markdown="markdown"
        :image="image"
        :image-url="imageUrl"
        :image-alt="imageAlt"
        mode="preview"
        :phone-preview="phoneWidth"
        @action="$emit('close')"
      />
    </div>
  </AnnouncementModalShell>
</template>

<script setup>
import { ref } from 'vue'
import AnnouncementModalShell from './AnnouncementModalShell.vue'
import AnnouncementViewer from './AnnouncementViewer.vue'

defineProps({
  markdown: { type: String, default: '' },
  image: { type: Object, default: null },
  imageUrl: { type: String, default: null },
  imageAlt: { type: String, default: '' }
})

defineEmits(['close'])

const phoneWidth = ref(false)
</script>

<style scoped>
.preview-wrap {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  width: 100%;
}

.preview-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 8px 6px 14px;
  border: 1px solid rgba(255, 255, 255, 0.18);
  border-radius: 999px;
  background: rgba(3, 4, 94, 0.7);
  color: #f7f2dc;
  font-family: var(--font-theme);
  font-size: 0.82rem;
  font-weight: 600;
  letter-spacing: 0.04em;
}

.preview-controls button {
  border: 1px solid rgba(255, 255, 255, 0.22);
  border-radius: 999px;
  padding: 5px 11px;
  background: rgba(255, 255, 255, 0.12);
  color: #ffffff;
  font: inherit;
  cursor: pointer;
}

.preview-controls button:hover {
  background: rgba(255, 255, 255, 0.22);
}

.preview-controls button:focus-visible {
  outline: 2px solid #e8c604;
  outline-offset: 2px;
}
</style>
