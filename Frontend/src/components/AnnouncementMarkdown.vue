<template>
  <div class="announcement-markdown">
    <template v-for="(block, index) in blocks" :key="index">
      <component
        :is="`h${block.level}`"
        v-if="block.type === 'heading'"
        class="announcement-markdown-heading"
      >
        <AnnouncementInline :nodes="block.inline" />
      </component>
      <ul v-else-if="block.type === 'list' && !block.ordered">
        <li v-for="(item, itemIndex) in block.items" :key="itemIndex">
          <AnnouncementInline :nodes="item" />
        </li>
      </ul>
      <ol v-else-if="block.type === 'list'">
        <li v-for="(item, itemIndex) in block.items" :key="itemIndex">
          <AnnouncementInline :nodes="item" />
        </li>
      </ol>
      <blockquote v-else-if="block.type === 'quote'">
        <AnnouncementInline :nodes="block.inline" />
      </blockquote>
      <p v-else>
        <AnnouncementInline :nodes="block.inline" />
      </p>
    </template>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import AnnouncementInline from './AnnouncementInline.vue'
import { parseAnnouncementMarkdown } from '@/utils/announcementMarkdown'

const props = defineProps({
  source: { type: String, default: '' }
})

const blocks = computed(() => parseAnnouncementMarkdown(props.source))
</script>

<style scoped>
.announcement-markdown {
  display: flex;
  flex-direction: column;
  gap: 0.95em;
  min-width: 0;
  color: #03045e;
  font-size: 1.02rem;
  line-height: 1.68;
  overflow-wrap: anywhere;
}

.announcement-markdown > :first-child {
  margin-top: 0;
}

.announcement-markdown > :last-child {
  margin-bottom: 0;
}

.announcement-markdown p {
  margin: 0;
}

.announcement-markdown-heading {
  margin: 0;
  font-size: 1.15rem;
  line-height: 1.25;
  color: #03045e;
}

.announcement-markdown ul,
.announcement-markdown ol {
  margin: 0;
  padding-left: 1.35rem;
}

.announcement-markdown li + li {
  margin-top: 0.25em;
}

.announcement-markdown blockquote {
  margin: 0;
  padding: 0.45em 0 0.45em 1em;
  border-left: 3px solid #e8c604;
  color: #334173;
  background: rgba(251, 247, 234, 0.55);
}

.announcement-markdown a {
  color: #005a9e;
  font-weight: 600;
  text-decoration: underline;
  text-underline-offset: 0.15em;
}
</style>
