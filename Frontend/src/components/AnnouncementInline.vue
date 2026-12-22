<template>
  <template v-for="(node, index) in nodes" :key="index">
    <template v-if="node.type === 'text'">{{ node.text }}</template>
    <br v-else-if="node.type === 'br'" />
    <strong v-else-if="node.type === 'strong'">
      <AnnouncementInline :nodes="node.children" />
    </strong>
    <em v-else-if="node.type === 'em'">
      <AnnouncementInline :nodes="node.children" />
    </em>
    <a
      v-else-if="node.type === 'link'"
      :href="node.href"
      target="_blank"
      rel="noopener noreferrer"
    >
      <AnnouncementInline :nodes="node.children" />
    </a>
  </template>
</template>

<script setup>
defineProps({
  nodes: { type: Array, default: () => [] }
})
</script>
