<template>
<div class="section-card">
  <div class="card-header-action">
    <h2>Login Screen</h2>
    <button class="btn-refresh" :disabled="loading" @click="reload">
      <AppIcon name="refresh" />
      <span>{{ loading ? 'Loading...' : 'Reload' }}</span>
    </button>
  </div>
  <p class="section-desc">
    These buttons sit in the blue strip at the very top of the login screen, before anyone
    signs in. Set a destination to an absolute <code>https://</code> address for another
    conference site (it opens in a new tab with an exit icon), or to a path inside this
    platform such as <code>/program</code> for the event program.
  </p>

  <div v-if="!loginLinks.length" class="empty-state">
    No login-screen buttons have been configured.
  </div>

  <div v-for="link in loginLinks" :key="link.id" class="login-link-row">
    <span class="login-link-label">{{ link.label }}</span>
    <input
      v-model="link.url"
      class="text-input"
      type="text"
      placeholder="https://..."
      :aria-label="`Destination for ${link.label}`"
      @input="loginLinksDirty = true"
    />
  </div>

  <div class="row-actions">
    <button class="btn-refresh" :disabled="saving || !loginLinksDirty" @click="saveLinks">
      {{ saving ? 'Saving...' : 'Save links' }}
    </button>
    <span v-if="loginLinksDirty" class="capacity-warning">Unsaved changes</span>
  </div>

  <div class="login-link-row login-link-create">
    <input
      v-model="newLabel"
      class="text-input"
      type="text"
      maxlength="80"
      placeholder="Button label"
      aria-label="New button label"
    />
    <input
      v-model="newUrl"
      class="text-input"
      type="text"
      maxlength="300"
      placeholder="https://... or /program"
      aria-label="New button destination"
      @keyup.enter="addLink"
    />
  </div>
  <div class="row-actions">
    <button
      class="btn-refresh"
      :disabled="saving || !newLabel.trim() || !newUrl.trim()"
      @click="addLink"
    >
      {{ saving ? 'Saving...' : 'Add link' }}
    </button>
  </div>
</div>
</template>

<script setup>
import { ref } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import apiClient from '@/api/client'
import { useToastStore } from '@/stores/toast'
import { useDisplaysOverview } from '../../composables/useDisplaysOverview'

const { loginLinks, loginLinksDirty, loading, loadDisplays } = useDisplaysOverview()
const toastStore = useToastStore()
const saving = ref(false)
const newLabel = ref('')
const newUrl = ref('')

// Reload is the deliberate way to discard an unsaved destination.
const reload = () => loadDisplays({ forceLoginLinks: true })

const saveLinks = async () => {
  saving.value = true
  try {
    for (const link of loginLinks.value) {
      await apiClient.patch(`/admin/login-links/${link.id}`, { url: link.url.trim() })
    }
    await loadDisplays({ forceLoginLinks: true })
    toastStore.showToast('Login-screen links have been saved.', 'success')
  } catch {
    // The global toast interceptor reports the error; keep the draft for a retry.
  } finally {
    saving.value = false
  }
}

const addLink = async () => {
  if (!newLabel.value.trim() || !newUrl.value.trim()) return
  saving.value = true
  try {
    await apiClient.post('/admin/login-links', {
      label: newLabel.value.trim(),
      url: newUrl.value.trim()
    })
    newLabel.value = ''
    newUrl.value = ''
    await loadDisplays({ forceLoginLinks: true })
    toastStore.showToast('Login-screen link has been added.', 'success')
  } catch {
    // The global toast interceptor reports the error; keep the draft for a retry.
  } finally {
    saving.value = false
  }
}
</script>
