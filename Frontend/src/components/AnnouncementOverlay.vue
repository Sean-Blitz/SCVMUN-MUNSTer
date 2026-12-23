<template>
  <AnnouncementModalShell
    v-if="announcements.panelOpen && announcements.message"
    :focus-key="focusKey"
  >
    <AnnouncementViewer
      :key="focusKey"
      :markdown="announcements.message.bodyMarkdown"
      :image="announcements.message.image"
      :image-url="announcements.imageUrl"
      :image-alt="announcements.imageAlt"
      :image-loading="announcements.imageLoading"
      :image-error="announcements.imageError"
      :mode="announcements.isRequired ? 'required' : 'review'"
      :busy="announcements.acknowledging"
      :error="announcements.ackError"
      @action="handleAction"
    />
  </AnnouncementModalShell>
</template>

<script setup>
import { computed } from 'vue'
import AnnouncementModalShell from './AnnouncementModalShell.vue'
import AnnouncementViewer from './AnnouncementViewer.vue'
import { useAnnouncementsStore } from '@/stores/announcements'

const announcements = useAnnouncementsStore()

const focusKey = computed(() => {
  const message = announcements.message
  return message ? `${message.id}:${message.revision}` : 'none'
})

const handleAction = () => {
  if (announcements.isRequired) announcements.acknowledge()
  else announcements.closeReview()
}
</script>
